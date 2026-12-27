"""Ba mốc so sánh của mô phỏng: mua và giữ từng mã, cả nhóm, và VN30 (spec 004, FR-008).

Mọi mốc mua ở giá mở cửa phiên thứ hai, là phiên sớm nhất mà chiến lược mua được, rồi bán hết ở giá
đóng cửa phiên cuối. Vốn và mức chi phí giống hệt chiến lược.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

import pandas as pd

from stock_analysis.backtest.simulation import (
    EquityPoint,
    Market,
    apply_rights,
    buy_unit,
    sell_unit,
    whole_lots,
)
from stock_analysis.config.schema import CostLevel, SimulationConfig


@dataclass(frozen=True)
class Benchmark:
    """Tài sản từng phiên của một mốc. `missing` là các phiên không có giá, không được tự điền."""

    equity: tuple[EquityPoint, ...]
    approximate: bool = False
    missing: tuple[date, ...] = ()


def buy_and_hold(
    market: Market, symbols: Sequence[str], *, config: SimulationConfig, cost: CostLevel
) -> Benchmark:
    """Chia đều vốn cho `symbols` rồi giữ đến cuối. Mở cửa ở trần thì mua ở phiên sau."""
    cash = config.capital
    budget = cash / len(symbols)
    shares: dict[str, float] = {}
    closes: dict[str, float] = {}
    approximate = False
    equity: list[EquityPoint] = []
    for index, day in enumerate(market.sessions):
        for symbol in symbols:
            bar = market.days[symbol].get(day)
            if bar is None:
                continue
            if symbol in shares:
                shares[symbol], money = apply_rights(shares[symbol], bar.rights)
                cash += money
                approximate |= bar.rights.approximate
            elif index > 0 and bar.open < bar.ceiling:
                unit = buy_unit(bar.open, cost)
                shares[symbol] = whole_lots(budget / unit, bar.rules.lot_size)
                cash -= shares[symbol] * unit
            closes[symbol] = bar.close
        invested = sum(count * closes[symbol] for symbol, count in shares.items())
        equity.append(EquityPoint(day, cash + invested, invested))
    for symbol, count in shares.items():
        last = max(market.days[symbol])
        tax = market.days[symbol][last].rules.sell_tax
        cash += count * sell_unit(closes[symbol], cost, tax)
    equity[-1] = EquityPoint(market.sessions[-1], cash, 0.0)
    return Benchmark(tuple(equity), approximate)


def missing_ranges(
    sessions: Sequence[date], missing: Sequence[date]
) -> list[tuple[date, date, int]]:
    """Gộp các phiên thiếu liền nhau thành (phiên đầu, phiên cuối, số phiên).

    Liền nhau tính theo `sessions`, nên cuối tuần và ngày nghỉ không cắt đôi một khoảng.
    """
    absent = set(missing)
    found: list[tuple[date, date, int]] = []
    for before, day in zip([None, *sessions], sessions, strict=False):
        if day not in absent:
            continue
        if before in absent:
            first, _, count = found[-1]
            found[-1] = (first, day, count + 1)
        else:
            found.append((day, day, 1))
    return found


def hold_index(
    prices: pd.DataFrame, sessions: Sequence[date], *, capital: float, cost: CostLevel
) -> Benchmark:
    """Giữ VN30 qua bảng giá `date`, `open`, `close` của chỉ số hoặc của quỹ.

    Mua được số lẻ và không tính thuế bán. Phiên thiếu giá không có trong `equity`.
    """
    known = {
        stamp.date(): (float(open_), float(close))
        for stamp, open_, close in zip(
            pd.to_datetime(prices["date"]), prices["open"], prices["close"], strict=True
        )
    }
    missing = tuple(day for day in sessions if day not in known)
    units: float | None = None
    equity: list[EquityPoint] = []
    for index, day in enumerate(sessions):
        if day not in known:
            continue
        open_, close = known[day]
        if units is None and index > 0:
            units = capital / buy_unit(open_, cost)
        value = capital if units is None else units * close
        equity.append(EquityPoint(day, value, 0.0 if units is None else value))
    if units is not None and equity:
        last = equity[-1].day
        equity[-1] = EquityPoint(last, units * sell_unit(known[last][1], cost, 0.0), 0.0)
    return Benchmark(tuple(equity), missing=missing)
