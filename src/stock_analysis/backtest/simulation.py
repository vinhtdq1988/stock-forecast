"""Mô phỏng chiến lược: khớp lệnh, tiền, ngày cổ phiếu về và sự kiện quyền (spec 004, US2).

Mọi hàm đều thuần. Quyết định ở cuối phiên *t* chỉ dùng dữ liệu đến *t* và được khớp ở giá mở cửa
phiên *t+1*. Thứ tự trong một phiên: sự kiện quyền, bán ở giá mở cửa, mua ở giá mở cửa, cắt lỗ hoặc
chốt lời trong phiên, rồi quyết định ở giá đóng cửa.
"""

import math
from collections import Counter, deque
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date
from typing import Literal

import pandas as pd

from stock_analysis.backtest.simulation_risk import (
    exit_in_session,
    limit_order,
    share_cash,
    share_sectors,
    stop_price,
    true_atr,
)
from stock_analysis.config.schema import CostLevel, SimulationConfig, VariantConfig
from stock_analysis.core.adjustment.factors import PreviousSession, day_factors
from stock_analysis.core.extra_data import BreadthDay
from stock_analysis.core.models import CorporateAction
from stock_analysis.core.trading_rules import DayRules, TradingRules, price_limits

Side = Literal["buy", "sell"]


@dataclass(frozen=True)
class SymbolInput:
    """Dữ liệu của một mã. `bars` là giá gốc, gồm cả lịch sử trước giai đoạn; `labels` là nhãn dự
    báo của khung đang dùng, theo ngày dự báo."""

    symbol: str
    exchange: str
    sector: str
    bars: pd.DataFrame
    actions: tuple[CorporateAction, ...]
    labels: Mapping[date, str]


@dataclass(frozen=True)
class Rights:
    """Ảnh hưởng của mọi sự kiện quyền trong một ngày lên mỗi cổ phiếu đang giữ.

    Sự kiện suy ra (`approximate`) chỉ có hệ số giá, nên số cổ phiếu được nhân nghịch đảo của hệ số:
    kết quả bằng lợi suất điều chỉnh.
    """

    multiplier: float = 1.0
    cash: float = 0.0
    approximate: bool = False


@dataclass(frozen=True)
class DayBar:
    """Một phiên của một mã. Mọi số chỉ tính từ dữ liệu đến hết phiên đó."""

    open: float
    high: float
    low: float
    close: float
    floor: float
    ceiling: float
    # Hệ số giá của ngày này (1 khi không có sự kiện).
    factor: float
    rights: Rights
    rules: DayRules
    atr: float | None
    average_value: float | None


@dataclass(frozen=True)
class Market:
    """Dữ liệu đã tính sẵn, dùng chung cho mọi biến thể và mức chi phí.

    `index_state[ngày]` và `breadth_state[ngày]` là kết quả của bộ lọc; trống là chưa đủ dữ liệu.
    """

    sessions: tuple[date, ...]
    inputs: Mapping[str, SymbolInput]
    days: Mapping[str, Mapping[date, DayBar]]
    index_state: Mapping[date, bool | None]
    breadth_state: Mapping[date, bool | None]


@dataclass(frozen=True)
class Order:
    """Kết quả của một lệnh trong một phiên. `shares` bằng 0 là không khớp, `reason` nêu vì sao."""

    decided_on: date
    day: date
    symbol: str
    side: Side
    shares: float
    price: float
    reason: str


@dataclass(frozen=True)
class Decision:
    """Lệnh đã quyết định ở cuối phiên `day`, trước khi biết phiên sau."""

    day: date
    symbol: str
    side: Side
    value: float
    reason: str


@dataclass(frozen=True)
class Trade:
    """Một vòng mua rồi bán hết. `cost` gồm phí mua; `proceeds` đã trừ phí, thuế và cộng cổ tức."""

    symbol: str
    sector: str
    entry_day: date
    exit_day: date
    shares: float
    cost: float
    proceeds: float
    sessions_held: int
    reason: str

    @property
    def pnl(self) -> float:
        return self.proceeds - self.cost


@dataclass(frozen=True)
class EquityPoint:
    """Tài sản ở cuối một phiên; `invested` là phần đang nằm trong cổ phiếu."""

    day: date
    equity: float
    invested: float


@dataclass(frozen=True)
class SimulationResult:
    """Kết quả của một biến thể ở một mức chi phí. `traded` là tổng giá trị mua và bán."""

    equity: tuple[EquityPoint, ...]
    orders: tuple[Order, ...]
    decisions: tuple[Decision, ...]
    trades: tuple[Trade, ...]
    blocked: Mapping[str, int]
    traded: float
    approximate: bool


# ------------------------------------------------------------------ chuẩn bị dữ liệu


def _rights(events: Sequence[CorporateAction], factor: float, previous: float) -> Rights:
    if any(item.factor is not None for item in events):
        return Rights(multiplier=1 / factor, approximate=True)
    dividend = sum(item.amount or 0.0 for item in events if item.type == "cash_dividend")
    bonus = sum(item.ratio or 0.0 for item in events if item.type != "rights_issue")
    # Quyền mua được tính bằng tiền theo giá trị lý thuyết: (giá sau quyền − giá phát hành) × tỷ lệ.
    after = previous * factor
    rights = sum(
        (item.ratio or 0.0) * max(after - (item.price or 0.0), 0.0)
        for item in events
        if item.type == "rights_issue"
    )
    return Rights(multiplier=1 + bonus, cash=dividend + rights)


def _symbol_days(
    item: SymbolInput, rules: TradingRules, config: SimulationConfig, first: date, last: date
) -> dict[date, DayBar]:
    """Các phiên của một mã từ `first` đến `last`; phần trước đó chỉ để tính ATR và thanh khoản."""
    bars = item.bars[item.bars["date"] <= pd.Timestamp(last)].sort_values("date")
    days = [stamp.date() for stamp in bars["date"]]
    opens, highs, lows, closes = (
        [float(value) for value in bars[name]] for name in ("open", "high", "low", "close")
    )
    values = [close * float(volume) for close, volume in zip(closes, bars["volume"], strict=True)]
    position = {day: i for i, day in enumerate(days)}

    # Sự kiện rơi vào ngày mã không có giá thì áp dụng ở phiên có giá đầu tiên sau đó.
    events: dict[date, list[CorporateAction]] = {}
    for action in item.actions:
        day = next((day for day in days if day >= action.ex_date), None)
        if day is not None and position[day] > 0:
            events.setdefault(day, []).append(action.model_copy(update={"ex_date": day}))

    def previous_close(day: date) -> PreviousSession:
        return PreviousSession(closes[position[day] - 1])

    changes = {
        change.ex_date: change.price
        for change in day_factors([a for found in events.values() for a in found], previous_close)
    }
    factors = [changes.get(day, 1.0) for day in days]
    references = [None if i == 0 else closes[i - 1] * factors[i] for i in range(len(days))]
    atr = true_atr(highs, lows, references, factors, config.risk.atr_sessions)

    found: dict[date, DayBar] = {}
    recent: deque[float] = deque(maxlen=config.liquidity.sessions)
    for i, day in enumerate(days):
        recent.append(values[i])
        if day < first:
            continue
        today = rules.on(day, item.exchange)
        reference = references[i]
        floor, ceiling = (0.0, math.inf) if reference is None else price_limits(reference, today)
        found[day] = DayBar(
            open=opens[i],
            high=highs[i],
            low=lows[i],
            close=closes[i],
            floor=floor,
            ceiling=ceiling,
            factor=factors[i],
            rights=(_rights(events[day], factors[i], closes[i - 1]) if day in events else Rights()),
            rules=today,
            atr=atr[i],
            average_value=(
                sum(recent) / len(recent) if len(recent) == config.liquidity.sessions else None
            ),
        )
    return found


def _index_states(
    index_bars: pd.DataFrame, sessions: Sequence[date], length: int
) -> dict[date, bool | None]:
    """Chỉ số đóng cửa có từ trung bình `length` phiên trở lên hay không."""
    closes = {
        stamp.date(): float(close)
        for stamp, close in zip(index_bars["date"], index_bars["close"], strict=True)
    }
    known = sorted(closes)
    position = {day: i for i, day in enumerate(known)}
    found: dict[date, bool | None] = {}
    for day in sessions:
        i = position.get(day)
        if i is None or i + 1 < length:
            found[day] = None
            continue
        average = math.fsum(closes[known[j]] for j in range(i + 1 - length, i + 1)) / length
        found[day] = closes[day] >= average
    return found


def _breadth_states(
    breadth: Sequence[BreadthDay], sessions: Sequence[date], length: int, minimum: float
) -> dict[date, bool | None]:
    """Tỷ lệ mã tăng trên tổng mã tăng và giảm, trung bình `length` phiên, có đạt mức tối thiểu."""
    shares = {
        item.day: item.advancing / (item.advancing + item.declining)
        for item in breadth
        if item.advancing + item.declining > 0
    }
    known = sorted(shares)
    position = {day: i for i, day in enumerate(known)}
    found: dict[date, bool | None] = {}
    for day in sessions:
        i = position.get(day)
        if i is None or i + 1 < length:
            found[day] = None
            continue
        average = math.fsum(shares[known[j]] for j in range(i + 1 - length, i + 1)) / length
        found[day] = average >= minimum
    return found


def prepare(
    inputs: Sequence[SymbolInput],
    *,
    sessions: Sequence[date],
    rules: TradingRules,
    config: SimulationConfig,
    index_bars: pd.DataFrame,
    breadth: Sequence[BreadthDay],
) -> Market:
    """Tính sẵn mọi thứ không phụ thuộc biến thể. Thứ tự mã đầu vào không ảnh hưởng kết quả."""
    if not sessions:
        raise ValueError("Giai đoạn mô phỏng không có phiên nào")
    ordered = {item.symbol: item for item in sorted(inputs, key=lambda one: one.symbol)}
    first, last = sessions[0], sessions[-1]
    filters = config.filters
    return Market(
        sessions=tuple(sessions),
        inputs=ordered,
        days={
            symbol: _symbol_days(item, rules, config, first, last)
            for symbol, item in ordered.items()
        },
        index_state=_index_states(index_bars, sessions, filters.index_sessions),
        breadth_state=_breadth_states(
            breadth, sessions, filters.breadth_sessions, filters.breadth_min
        ),
    )


# ------------------------------------------------------------------ khớp lệnh


def buy_unit(price: float, cost: CostLevel) -> float:
    """Tiền phải trả cho một cổ phiếu mua ở `price`, gồm trượt giá và phí."""
    return price * (1 + cost.slippage) * (1 + cost.fee)


def sell_unit(price: float, cost: CostLevel, tax: float) -> float:
    """Tiền nhận về cho một cổ phiếu bán ở `price`, sau trượt giá, phí và thuế."""
    return price * (1 - cost.slippage) * (1 - cost.fee - tax)


def whole_lots(shares: float, lot: int) -> int:
    return math.floor(shares / lot + 1e-9) * lot


def apply_rights(shares: float, rights: Rights) -> tuple[float, float]:
    """(số cổ phiếu, tiền nhận) sau ngày không hưởng quyền. Cổ phiếu thưởng thật làm tròn xuống."""
    after = shares * rights.multiplier
    if not rights.approximate and rights.multiplier != 1:
        after = math.floor(after + 1e-9)
    return after, shares * rights.cash


@dataclass
class _Position:
    symbol: str
    shares: float
    bought: float
    cost: float
    entry_day: date
    entry_index: int
    sellable_from: int
    last_up: int
    last_close: float
    stop: float | None
    take: float | None
    proceeds: float = 0.0
    exit_reason: str | None = None
    exit_decided: date | None = None


@dataclass
class _Pending:
    symbol: str
    value: float
    decided_on: date
    index: int
    reasons: tuple[str, ...]


@dataclass
class _Book:
    """Sổ tiền và vị thế của một lần mô phỏng."""

    market: Market
    config: SimulationConfig
    variant: VariantConfig
    cost: CostLevel
    cash: float
    positions: dict[str, _Position] = field(default_factory=dict)
    pending: list[_Pending] = field(default_factory=list)
    orders: list[Order] = field(default_factory=list)
    decisions: list[Decision] = field(default_factory=list)
    trades: list[Trade] = field(default_factory=list)
    equity: list[EquityPoint] = field(default_factory=list)
    traded: float = 0.0
    approximate: bool = False

    # -------------------------------------------------------------- trong phiên

    def corporate_events(self, day: date) -> None:
        for symbol, held in self.positions.items():
            bar = self.market.days[symbol].get(day)
            if bar is None or bar.factor == 1 and bar.rights == Rights():
                continue
            held.shares, money = apply_rights(held.shares, bar.rights)
            self.cash += money
            held.proceeds += money
            held.stop = None if held.stop is None else held.stop * bar.factor
            held.take = None if held.take is None else held.take * bar.factor
            held.last_close *= bar.factor
            self.approximate |= bar.rights.approximate

    def _refuse(self, decided: date, day: date, symbol: str, side: Side, reason: str) -> None:
        self.orders.append(Order(decided, day, symbol, side, 0, 0.0, reason))

    def _sell(self, held: _Position, day: date, index: int, price: float, reason: str) -> None:
        """Bán ở `price`, tối đa bằng giới hạn thanh khoản; phần còn lại chờ phiên sau."""
        bar = self.market.days[held.symbol][day]
        shares: float = held.shares
        if reason != "end_of_period" and bar.average_value is not None:
            # Dùng thanh khoản đã biết trước phiên: bình quân của phiên liền trước.
            known = self._average_before(held.symbol, index)
            if known is not None and shares * price > self.config.liquidity.share * known:
                limit = self.config.liquidity.share * known / price
                shares = min(shares, whole_lots(limit, bar.rules.lot_size))
        decided = held.exit_decided or day
        if shares <= 0:
            self._refuse(decided, day, held.symbol, "sell", "liquidity")
            return
        money = shares * sell_unit(price, self.cost, bar.rules.sell_tax)
        self.cash += money
        self.traded += shares * price
        held.proceeds += money
        held.shares -= shares
        partial = held.shares > 0
        self.orders.append(
            Order(
                decided, day, held.symbol, "sell", shares, price, "liquidity" if partial else reason
            )
        )
        if partial:
            return
        del self.positions[held.symbol]
        self.trades.append(
            Trade(
                symbol=held.symbol,
                sector=self.market.inputs[held.symbol].sector,
                entry_day=held.entry_day,
                exit_day=day,
                shares=held.bought,
                cost=held.cost,
                proceeds=held.proceeds,
                sessions_held=index - held.entry_index,
                reason=reason,
            )
        )

    def _average_before(self, symbol: str, index: int) -> float | None:
        for earlier in range(index - 1, -1, -1):
            bar = self.market.days[symbol].get(self.market.sessions[earlier])
            if bar is not None:
                return bar.average_value
        return None

    def sell_at_open(self, day: date, index: int) -> None:
        for held in list(self.positions.values()):
            bar = self.market.days[held.symbol].get(day)
            gapped = bar is not None and held.stop is not None and bar.open <= held.stop
            if gapped and held.exit_reason != "stop_loss":
                held.exit_reason, held.exit_decided = "stop_loss", day
            if held.exit_reason is None:
                continue
            decided = held.exit_decided or day
            if bar is None:
                self._refuse(decided, day, held.symbol, "sell", "no_price")
            elif index < held.sellable_from:
                self._refuse(decided, day, held.symbol, "sell", "not_settled")
            elif bar.open <= bar.floor:
                self._refuse(decided, day, held.symbol, "sell", "floor")
            else:
                self._sell(held, day, index, bar.open, held.exit_reason)

    def _held_by_sector(self, *, staying: bool) -> dict[str, float]:
        """Giá trị đang giữ theo ngành; `staying` bỏ các vị thế đang chờ bán."""
        found: dict[str, float] = {}
        for held in self.positions.values():
            if staying and held.exit_reason is not None:
                continue
            sector = self.market.inputs[held.symbol].sector
            found[sector] = found.get(sector, 0.0) + held.shares * held.last_close
        return found

    def _value(self) -> float:
        return self.cash + sum(item.shares * item.last_close for item in self.positions.values())

    def _within_sectors(
        self, values: Mapping[str, float], *, staying: bool
    ) -> tuple[dict[str, float], set[str]]:
        if not self.variant.risk:
            return dict(values), set()
        return share_sectors(
            values,
            sectors={symbol: self.market.inputs[symbol].sector for symbol in values},
            held=self._held_by_sector(staying=staying),
            equity=self._value(),
            max_weight=self.config.risk.max_sector_weight,
        )

    def buy_at_open(self, day: date, index: int) -> None:
        waiting, self.pending = self.pending, []
        ready: dict[str, _Pending] = {}
        for item in waiting:
            bar = self.market.days[item.symbol].get(day)
            if bar is None:
                self._refuse(item.decided_on, day, item.symbol, "buy", "no_price")
            elif bar.open >= bar.ceiling:
                self._refuse(item.decided_on, day, item.symbol, "buy", "ceiling")
            else:
                ready[item.symbol] = item
        # Lệnh bán chưa khớp vẫn chiếm chỗ của ngành, nên xét lại trần ngành trước khi mua.
        values, sector_cut = self._within_sectors(
            {symbol: item.value for symbol, item in ready.items()}, staying=False
        )
        values, cash_cut = share_cash(values, self.cash)
        for symbol, item in ready.items():
            bar = self.market.days[symbol][day]
            reasons = list(item.reasons)
            if symbol in sector_cut and "sector_weight" not in reasons:
                reasons.append("sector_weight")
            if cash_cut:
                reasons.append("cash")
            unit = buy_unit(bar.open, self.cost)
            shares = whole_lots(values[symbol] / unit, bar.rules.lot_size)
            if shares <= 0:
                self._refuse(
                    item.decided_on, day, symbol, "buy", ",".join([*reasons, "below_one_lot"])
                )
                continue
            self._open(item, bar, day, index, shares, unit)
            self.orders.append(
                Order(item.decided_on, day, symbol, "buy", shares, bar.open, ",".join(reasons))
            )

    def _open(
        self, item: _Pending, bar: DayBar, day: date, index: int, shares: int, unit: float
    ) -> None:
        self.cash -= shares * unit
        self.traded += shares * bar.open
        stop = take = None
        known = self.market.days[item.symbol][item.decided_on].atr
        if self.variant.risk and known is not None:
            entry, atr, risk = (
                bar.open * (1 + self.cost.slippage),
                known * bar.factor,
                self.config.risk,
            )
            stop = stop_price(entry, atr, risk.stop_atr)
            take = None if risk.take_profit_atr is None else entry + risk.take_profit_atr * atr
        self.positions[item.symbol] = _Position(
            symbol=item.symbol,
            shares=shares,
            bought=shares,
            cost=shares * unit,
            entry_day=day,
            entry_index=index,
            sellable_from=index + bar.rules.settlement,
            last_up=item.index,
            last_close=bar.open,
            stop=stop,
            take=take,
        )

    def exit_inside(self, day: date, index: int) -> None:
        """Cắt lỗ và chốt lời trong phiên. Chưa bán được thì cắt lỗ chờ, chốt lời bỏ qua."""
        for held in list(self.positions.values()):
            bar = self.market.days[held.symbol].get(day)
            if bar is None:
                continue
            found = exit_in_session(bar.open, bar.high, bar.low, stop=held.stop, take=held.take)
            if found is None or held.exit_reason == "stop_loss":
                continue
            price, reason = found
            if index >= held.sellable_from and bar.open > bar.floor:
                held.exit_reason, held.exit_decided = reason, day
                self._sell(held, day, index, price, reason)
            elif reason == "stop_loss":
                held.exit_reason, held.exit_decided = reason, day

    # -------------------------------------------------------------- cuối phiên

    def close(self, day: date) -> None:
        for held in self.positions.values():
            bar = self.market.days[held.symbol].get(day)
            if bar is not None:
                held.last_close = bar.close
        value = self._value()
        self.equity.append(EquityPoint(day, value, value - self.cash))

    def _blocked_by_filter(self, day: date) -> str | None:
        checks = [
            (self.variant.index_filter, self.market.index_state, "index"),
            (self.variant.breadth_filter, self.market.breadth_state, "breadth"),
        ]
        for used, state, name in checks:
            if used and not state[day]:
                return f"{name}_no_data" if state[day] is None else f"{name}_filter"
        return None

    def decide(self, day: date, index: int) -> None:
        blocked = self._blocked_by_filter(day)
        equity = self._value()
        weight = self.config.target_weight
        share = 1 / len(self.market.inputs) if weight == "equal" else weight
        risk = self.config.risk
        wanted: dict[str, tuple[float, tuple[str, ...]]] = {}
        for symbol, item in self.market.inputs.items():
            label = item.labels.get(day)
            held = self.positions.get(symbol)
            if held is not None:
                self._decide_exit(held, label, day, index)
                continue
            if label != "UP":
                continue
            bar = self.market.days[symbol].get(day)
            if blocked is not None or bar is None:
                self._refuse(day, day, symbol, "buy", blocked or "no_price")
                continue
            if self.variant.risk and bar.atr is None:
                self._refuse(day, day, symbol, "buy", "no_atr")
                continue
            value, reasons = limit_order(
                share * equity,
                equity=equity,
                average_value=bar.average_value,
                liquidity_share=self.config.liquidity.share,
                max_weight=risk.max_symbol_weight if self.variant.risk else None,
            )
            if value <= 0:
                self._refuse(day, day, symbol, "buy", ",".join(reasons))
                continue
            wanted[symbol] = value, reasons
        values, cut = self._within_sectors(
            {symbol: value for symbol, (value, _) in wanted.items()}, staying=True
        )
        for symbol, (_, reasons) in wanted.items():
            why = (*reasons, "sector_weight") if symbol in cut else reasons
            if values[symbol] <= 0:
                self._refuse(day, day, symbol, "buy", ",".join(why))
                continue
            self.pending.append(_Pending(symbol, values[symbol], day, index, why))
            self.decisions.append(Decision(day, symbol, "buy", values[symbol], ",".join(why)))

    def _decide_exit(self, held: _Position, label: str | None, day: date, index: int) -> None:
        if label == "UP":
            held.last_up = index
            if held.exit_reason in ("down_signal", "expired"):
                held.exit_reason = held.exit_decided = None
            return
        if held.exit_reason is not None:
            return
        if label == "DOWN":
            held.exit_reason = "down_signal"
        elif index - held.last_up >= self.config.rules.hold_sessions:
            held.exit_reason = "expired"
        else:
            return
        held.exit_decided = day
        self.decisions.append(Decision(day, held.symbol, "sell", 0.0, held.exit_reason))

    def liquidate(self, day: date, index: int) -> None:
        """Cuối giai đoạn bán hết ở giá đóng cửa; mã thiếu giá phiên cuối thì dùng giá gần nhất."""
        for held in list(self.positions.values()):
            bars = self.market.days[held.symbol]
            last = day if day in bars else max(found for found in bars if found <= day)
            self._sell(held, last, index, bars[last].close, "end_of_period")
        self.equity[-1] = EquityPoint(day, self.cash, 0.0)


def simulate(
    market: Market, *, config: SimulationConfig, variant: VariantConfig, cost: CostLevel
) -> SimulationResult:
    """Chạy một biến thể ở một mức chi phí trên toàn giai đoạn."""
    book = _Book(market, config, variant, cost, cash=config.capital)
    final = len(market.sessions) - 1
    for index, day in enumerate(market.sessions):
        book.corporate_events(day)
        book.sell_at_open(day, index)
        book.buy_at_open(day, index)
        book.exit_inside(day, index)
        book.close(day)
        if index < final:
            book.decide(day, index)
        else:
            book.liquidate(day, index)
    blocked: Counter[str] = Counter()
    for order in book.orders:
        # Lệnh bán khớp hết có `reason` là lý do bán, không phải lý do bị chặn.
        if order.side == "buy" or order.shares == 0 or order.reason == "liquidity":
            blocked.update(reason for reason in order.reason.split(",") if reason)
    return SimulationResult(
        equity=tuple(book.equity),
        orders=tuple(book.orders),
        decisions=tuple(book.decisions),
        trades=tuple(book.trades),
        blocked=dict(sorted(blocked.items())),
        traded=book.traded,
        approximate=book.approximate,
    )
