"""Khớp lệnh mô phỏng: mỗi tiêu chí một kịch bản tính tay (spec 004, US2).

Mỗi mã có 30 phiên khởi động giống hệt nhau: đóng cửa 20.000, cao 20.100, thấp 19.900, một triệu cổ
phiếu. Vì vậy ATR = 200 và giá trị giao dịch bình quân = 20 tỷ, tức mỗi lệnh tối đa 1 tỷ.
"""

from collections.abc import Mapping, Sequence
from datetime import date, timedelta
from typing import Any

import pandas as pd
import pytest

from stock_analysis.backtest.simulation import (
    Market,
    SimulationResult,
    SymbolInput,
    prepare,
    simulate,
)
from stock_analysis.config.schema import CostLevel, SimulationConfig, VariantConfig
from stock_analysis.config.trading_rules import parse_trading_rules
from stock_analysis.core.extra_data import BreadthDay
from stock_analysis.core.models import CorporateAction

WARMUP = 30
VOLUME = 1_000_000
FLAT = (20_000.0, 20_100.0, 19_900.0, 20_000.0)
FREE = CostLevel(name="free", fee=0.0, slippage=0.0)
MAIN = VariantConfig(name="main", risk=True, index_filter=False, breadth_filter=False)
NO_RISK = VariantConfig(name="no_risk", risk=False, index_filter=False, breadth_filter=False)
INDEX = VariantConfig(name="index_filter", risk=True, index_filter=True, breadth_filter=False)
BREADTH = VariantConfig(name="both", risk=True, index_filter=True, breadth_filter=True)
Prices = tuple[float, float, float, float]


def weekdays(start: date, count: int) -> list[date]:
    found: list[date] = []
    day = start
    while len(found) < count:
        if day.weekday() < 5:
            found.append(day)
        day += timedelta(days=1)
    return found


def rule(value: Any) -> dict[str, Any]:
    return {
        "HOSE": [
            {"from": date(2016, 1, 1), "to": None, "value": value, "source": "x", "verified": True}
        ]
    }


def table(**changes: Any) -> dict[str, Any]:
    return {
        "lot_size": rule(100),
        "price_band": rule(0.07),
        "tick_size": rule([[0, 10], [10_000, 50], [50_000, 100]]),
        "sell_tax": rule(0.0),
        "settlement": rule(3),
        **changes,
    }


def world(
    prices: Mapping[str, Sequence[Prices]],
    labels: Mapping[str, Mapping[int, str]],
    *,
    config: SimulationConfig | None = None,
    actions: Mapping[str, Sequence[CorporateAction]] | None = None,
    sectors: Mapping[str, str] | None = None,
    start: date = date(2023, 1, 2),
    rules: dict[str, Any] | None = None,
    index: Sequence[float] | None = None,
    breadth: Sequence[BreadthDay] = (),
    volume: int = VOLUME,
) -> Market:
    """`prices[mã][i]` là giá phiên mô phỏng thứ `i`; `labels[mã][i]` là dự báo cuối phiên đó."""
    length = len(next(iter(prices.values())))
    days = weekdays(start, WARMUP + length)
    sessions = days[WARMUP:]
    inputs = []
    for symbol, rows in prices.items():
        every = [FLAT] * WARMUP + list(rows)
        frame = pd.DataFrame(every, columns=["open", "high", "low", "close"])
        frame.insert(0, "date", pd.to_datetime(pd.Series(days)))
        frame["volume"] = volume
        inputs.append(
            SymbolInput(
                symbol=symbol,
                exchange="HOSE",
                sector=(sectors or {}).get(symbol, symbol),
                bars=frame,
                actions=tuple((actions or {}).get(symbol, ())),
                labels={sessions[i]: name for i, name in labels.get(symbol, {}).items()},
            )
        )
    closes = [100.0] * len(days) if index is None else list(index)
    index_bars = pd.DataFrame({"date": pd.to_datetime(pd.Series(days[-len(closes) :]))})
    index_bars["close"] = closes
    return prepare(
        inputs,
        sessions=sessions,
        rules=parse_trading_rules(rules or table()),
        config=config or SimulationConfig(),
        index_bars=index_bars,
        breadth=breadth,
    )


def run(
    market: Market,
    *,
    variant: VariantConfig = MAIN,
    cost: CostLevel = FREE,
    config: SimulationConfig | None = None,
) -> SimulationResult:
    return simulate(market, config=config or SimulationConfig(), variant=variant, cost=cost)


def fills(result: SimulationResult) -> list[tuple[str, date, float, float]]:
    return [(o.side, o.day, o.shares, o.price) for o in result.orders if o.shares > 0]


def reasons(result: SimulationResult) -> list[tuple[str, date, str]]:
    return [(o.side, o.day, o.reason) for o in result.orders if o.shares == 0]


# --- tiêu chí 1, 2, 3 ---------------------------------------------------------------------------


def test_a_signal_is_filled_at_the_next_open() -> None:
    market = world({"AAA": [FLAT, (20_500, 20_600, 20_400, 20_500), FLAT]}, {"AAA": {0: "UP"}})

    result = run(market)

    # Một mã nên tỷ trọng mục tiêu 100% bị giảm còn 20% = 200 triệu; / 20.500 = 9.756 → 9.700.
    assert fills(result)[0] == ("buy", market.sessions[1], 9_700, 20_500)


def test_fee_slippage_and_tax_are_charged() -> None:
    rows = [FLAT] * 8
    market = world({"AAA": rows}, {"AAA": {0: "UP", 1: "DOWN"}}, rules=table(sell_tax=rule(0.001)))

    result = run(market, cost=CostLevel(name="mid", fee=0.0015, slippage=0.001))

    # Mua: 20.000 × 1,001 × 1,0015 = 20.050,03 mỗi cổ phiếu; 200 triệu / 20.050,03 → 9.900.
    # Bán: 20.000 × 0,999 = 19.980; × (1 − 0,0015 − 0,001) = 19.930,05 mỗi cổ phiếu.
    [trade] = result.trades
    assert trade.shares == 9_900
    assert trade.cost == pytest.approx(9_900 * 20_050.03)
    assert trade.proceeds == pytest.approx(9_900 * 19_930.05)
    assert result.equity[-1].equity == pytest.approx(1e9 - 9_900 * (20_050.03 - 19_930.05))


def test_a_buy_at_the_ceiling_is_not_filled() -> None:
    # Tham chiếu 20.000 → trần 21.400.
    market = world({"AAA": [FLAT, (21_400,) * 4, (21_400,) * 4]}, {"AAA": {0: "UP"}})

    result = run(market)

    assert fills(result) == []
    assert reasons(result) == [("buy", market.sessions[1], "ceiling")]


def test_a_sell_at_the_floor_waits_for_the_next_session() -> None:
    # Phiên 4 mở ở sàn 18.600; phiên 5 mở 18.500, sàn mới là 17.298 → 17.300, nên bán được.
    rows = [FLAT] * 4 + [(18_600,) * 4, (18_500, 18_600, 18_400, 18_500), FLAT]
    market = world({"AAA": rows}, {"AAA": {0: "UP", 3: "DOWN"}})

    result = run(market, variant=NO_RISK)

    assert ("sell", market.sessions[4], "floor") in reasons(result)
    assert fills(result)[1][1:4:2] == (market.sessions[5], 18_500)


def test_shares_cannot_be_sold_before_they_arrive() -> None:
    market = world({"AAA": [FLAT] * 7}, {"AAA": {0: "UP", 1: "DOWN"}})

    result = run(market)

    # Mua ở phiên 1, phải chờ 3 phiên: phiên 4 mới bán được.
    assert reasons(result) == [
        ("sell", market.sessions[2], "not_settled"),
        ("sell", market.sessions[3], "not_settled"),
    ]
    assert fills(result)[1][:2] == ("sell", market.sessions[4])


# --- tiêu chí 4, 5 và cách thoát ------------------------------------------------------------------


def test_down_never_opens_a_position() -> None:
    result = run(world({"AAA": [FLAT] * 6}, {"AAA": dict.fromkeys(range(6), "DOWN")}))

    assert result.orders == ()
    assert {point.equity for point in result.equity} == {1e9}


def test_not_enough_money_for_one_lot_drops_the_order() -> None:
    config = SimulationConfig(capital=1_000_000)
    market = world({"AAA": [FLAT] * 3}, {"AAA": {0: "UP"}}, config=config)

    # 20% của 1 triệu là 200.000 đồng, chỉ đủ 10 cổ phiếu trong khi một lô là 100.
    assert reasons(run(market, config=config)) == [
        ("buy", market.sessions[1], "symbol_weight,below_one_lot")
    ]


def test_a_position_is_closed_five_sessions_after_the_latest_up() -> None:
    market = world({"AAA": [FLAT] * 10}, {"AAA": {0: "UP", 2: "UP"}})

    [trade] = run(market).trades

    # Dự báo tăng gần nhất ở phiên 2; hết 5 phiên ở phiên 7, bán ở giá mở cửa phiên 8.
    assert (trade.exit_day, trade.reason) == (market.sessions[8], "expired")


def test_everything_is_sold_at_the_last_close() -> None:
    rows = [FLAT, FLAT, (20_000, 20_300, 19_950, 20_200)]
    market = world({"AAA": rows}, {"AAA": {0: "UP"}})

    result = run(market, cost=CostLevel(name="x", fee=0.0, slippage=0.01))

    # Mua: 200 triệu / 20.200 → 9.900. Bán ở đóng cửa: 20.200 × 0,99 = 19.998.
    [trade] = result.trades
    assert (trade.exit_day, trade.reason) == (market.sessions[2], "end_of_period")
    assert trade.pnl == pytest.approx(9_900 * (19_998 - 20_200))
    assert result.equity[-1].equity == pytest.approx(1e9 + trade.pnl)


# --- tiêu chí 6, 8 -------------------------------------------------------------------------------


def test_each_order_uses_the_rules_of_its_own_fill_day() -> None:
    lots = rule(10)
    lots["HOSE"][0]["to"] = date(2020, 12, 31)
    lots["HOSE"].append({**rule(100)["HOSE"][0], "from": date(2021, 1, 1)})
    config = SimulationConfig(capital=13_000_000)
    market = world(
        {"AAA": [FLAT] * 4, "BBB": [FLAT] * 4},
        {"AAA": {0: "UP"}, "BBB": {1: "UP"}},
        config=config,
        start=date(2020, 11, 18),
        rules=table(lot_size=lots),
    )
    assert [day.isoformat() for day in market.sessions[1:3]] == ["2020-12-31", "2021-01-01"]

    # 20% của 13 triệu = 2,6 triệu = 130 cổ phiếu: lô 10 mua đủ 130, lô 100 chỉ mua 100.
    bought = [item[2] for item in fills(run(market, config=config)) if item[0] == "buy"]
    assert bought == [130, 100]


def action(kind: str, day: date, **values: float) -> CorporateAction:
    source = "csv_cafef" if kind == "inferred" else "manual"
    return CorporateAction.model_validate(
        {"symbol": "AAA", "ex_date": day, "type": kind, "source": source, **values}
    )


def held_through(event: CorporateAction, price: float) -> tuple[SimulationResult, Market]:
    """Mua 10.000 cổ phiếu ở phiên 1 (giá 20.000), giữ qua ngày sự kiện ở phiên 2."""
    after = (price, price + 50, price - 50, price)
    market = world(
        {"AAA": [FLAT, FLAT, after, after]}, {"AAA": {0: "UP"}}, actions={"AAA": [event]}
    )
    return run(market), market


EX_DAY = weekdays(date(2023, 1, 2), WARMUP + 3)[-1]


def test_a_real_cash_dividend_is_paid_in_cash() -> None:
    result, market = held_through(action("cash_dividend", EX_DAY, amount=1_000), 19_000)

    # 10.000 × 1.000 = 10 triệu tiền mặt, bù đúng phần giá giảm.
    assert market.sessions[2] == EX_DAY
    assert result.equity[-1].equity == pytest.approx(1e9)
    assert result.trades[0].shares == 10_000
    assert result.trades[0].proceeds == pytest.approx(10_000 * 19_000 + 10_000_000)
    assert not result.approximate


def test_real_bonus_shares_are_added() -> None:
    result, _ = held_through(action("stock_dividend", EX_DAY, ratio=0.25), 16_000)

    # 10.000 × 1,25 = 12.500 cổ phiếu × 16.000 = 200 triệu.
    assert result.trades[0].proceeds == pytest.approx(200_000_000)
    assert fills(result)[1][2] == 12_500


def test_an_inferred_event_uses_the_adjusted_return_and_is_marked_approximate() -> None:
    result, _ = held_through(action("inferred", EX_DAY, factor=0.8), 16_000)

    assert result.equity[-1].equity == pytest.approx(1e9)
    assert result.approximate


# --- ghép quản trị rủi ro -------------------------------------------------------------------------


def test_orders_over_the_cash_are_cut_by_the_same_ratio_in_any_order() -> None:
    config = SimulationConfig(target_weight=0.8)
    prices = {"AAA": [FLAT] * 3, "BBB": [FLAT] * 3}
    labels = {"AAA": {0: "UP"}, "BBB": {0: "UP"}}

    forward = run(world(prices, labels, config=config), variant=NO_RISK, config=config)
    swapped = {name: prices[name] for name in ("BBB", "AAA")}
    backward = run(world(swapped, labels, config=config), variant=NO_RISK, config=config)

    # Cần 1,6 tỷ mà có 1 tỷ: mỗi lệnh còn 500 triệu = 25.000 cổ phiếu.
    assert [item[2] for item in fills(forward) if item[0] == "buy"] == [25_000, 25_000]
    assert forward == backward
    assert forward.blocked["cash"] == 2


def test_orders_over_the_sector_limit_are_cut_by_the_same_ratio() -> None:
    names = ("AAA", "BBB", "CCC")
    config = SimulationConfig(target_weight=0.2)
    market = world(
        {name: [FLAT] * 3 for name in names},
        {name: {0: "UP"} for name in names},
        config=config,
        sectors=dict.fromkeys(names, "bank"),
    )

    result = run(market, config=config)

    # 3 × 200 triệu = 600 triệu, trần ngành 400 triệu: mỗi lệnh 133,33 triệu = 6.666 → 6.600.
    assert [item[2] for item in fills(result) if item[0] == "buy"] == [6_600] * 3
    assert result.blocked["sector_weight"] == 3


def test_after_a_stop_only_a_new_up_buys_again() -> None:
    # Mua 20.000 ở phiên 1, cắt lỗ 19.600. Phiên 4 chạm mức đó.
    dip = (19_900, 19_950, 19_500, 19_700)
    rows = [FLAT] * 4 + [dip] + [FLAT] * 5
    stopped = run(world({"AAA": rows}, {"AAA": {0: "UP"}}))
    market = world({"AAA": rows}, {"AAA": {0: "UP", 6: "UP"}})

    assert [item[0] for item in fills(stopped)] == ["buy", "sell"]
    assert stopped.trades[0].reason == "stop_loss"
    again = [item for item in fills(run(market)) if item[0] == "buy"]
    assert [item[1] for item in again] == [market.sessions[1], market.sessions[7]]


def test_no_risk_ignores_stops_and_weights() -> None:
    dip = (19_900, 19_950, 19_500, 19_700)
    market = world({"AAA": [FLAT] * 4 + [dip, FLAT]}, {"AAA": {0: "UP", 3: "UP"}})

    result = run(market, variant=NO_RISK)

    # Tỷ trọng 100% = 1 tỷ, bằng đúng giới hạn thanh khoản 1 tỷ: 50.000 cổ phiếu.
    assert fills(result)[0][2] == 50_000
    assert result.trades[0].reason == "end_of_period"


# --- bộ lọc ---------------------------------------------------------------------------------------


def index_ending_at(last: float) -> list[float]:
    """49 phiên bằng 100 rồi phiên 0 của mô phỏng bằng `last`, các phiên sau giữ nguyên."""
    return [100.0] * WARMUP + [last] * 3


def test_the_index_filter_needs_enough_history() -> None:
    market = world({"AAA": [FLAT] * 3}, {"AAA": {0: "UP"}}, index=index_ending_at(100.0))

    result = run(market, variant=INDEX)

    assert fills(result) == []
    assert result.blocked == {"index_no_data": 1}


@pytest.mark.parametrize(("last", "bought"), [(100.0, True), (99.0, False)])
def test_the_index_filter_allows_buying_exactly_at_the_average(last: float, bought: bool) -> None:
    config = SimulationConfig.model_validate({"filters": {"index_sessions": 20}})
    market = world(
        {"AAA": [FLAT] * 3}, {"AAA": {0: "UP"}}, config=config, index=index_ending_at(last)
    )

    result = run(market, variant=INDEX, config=config)

    assert bool(fills(result)) is bought
    assert result.blocked == ({"symbol_weight": 1} if bought else {"index_filter": 1})


def breadth_days(sessions: Sequence[date], advancing: int) -> list[BreadthDay]:
    return [BreadthDay(day, advancing, 200 - advancing, 50) for day in sessions]


@pytest.mark.parametrize(
    ("count", "advancing", "reason"),
    [(5, 100, None), (5, 99, "breadth_filter"), (4, 150, "breadth_no_data")],
)
def test_the_breadth_filter_at_its_edge(count: int, advancing: int, reason: str | None) -> None:
    config = SimulationConfig.model_validate({"filters": {"index_sessions": 20}})
    days = weekdays(date(2023, 1, 2), WARMUP + 3)
    known = breadth_days(days[WARMUP + 1 - count : WARMUP + 1], advancing)
    market = world({"AAA": [FLAT] * 3}, {"AAA": {0: "UP"}}, config=config, breadth=known)

    result = run(market, variant=BREADTH, config=config)

    assert bool(fills(result)) is (reason is None)
    if reason is not None:
        assert result.blocked == {reason: 1}


def test_a_filter_never_forces_a_sale() -> None:
    config = SimulationConfig.model_validate({"filters": {"index_sessions": 20}})
    index = [100.0] * (WARMUP + 1) + [50.0] * 5
    market = world({"AAA": [FLAT] * 6}, {"AAA": {0: "UP"}}, config=config, index=index)

    assert run(market, variant=INDEX, config=config).trades[0].reason == "end_of_period"
