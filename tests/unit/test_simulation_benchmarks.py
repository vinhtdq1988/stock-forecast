"""Ba mốc so sánh: từng mã, cả nhóm và VN30 (spec 004, FR-008, tiêu chí 21)."""

import pandas as pd
import pytest

from stock_analysis.backtest.simulation_benchmarks import (
    buy_and_hold,
    hold_index,
    missing_ranges,
)
from stock_analysis.config.schema import CostLevel, SimulationConfig
from tests.unit.test_simulation import EX_DAY, FLAT, FREE, action, weekdays, world

MID = CostLevel(name="mid", fee=0.0015, slippage=0.001)
UP = (20_500.0, 21_050.0, 20_450.0, 21_000.0)
DAYS = weekdays(pd.Timestamp("2024-01-01").date(), 4)


def test_the_group_splits_the_capital_and_pays_the_same_costs() -> None:
    market = world({"AAA": [FLAT, FLAT, UP], "BBB": [FLAT, FLAT, UP]}, {})

    found = buy_and_hold(market, ["AAA", "BBB"], config=SimulationConfig(), cost=MID)

    # Mỗi mã 500 triệu / 20.050,03 = 24.937 → 24.900 cổ phiếu.
    # Bán ở 21.000 × 0,999 × 0,9985 = 20.947,5315.
    assert found.equity[0].equity == 1e9
    assert found.equity[-1].equity == pytest.approx(1e9 + 49_800 * (20_947.5315 - 20_050.03))
    assert found.equity[-1].invested == 0


def test_one_symbol_gets_the_whole_capital() -> None:
    market = world({"AAA": [FLAT, FLAT, UP], "BBB": [FLAT] * 3}, {})

    found = buy_and_hold(market, ["AAA"], config=SimulationConfig(), cost=FREE)

    # 1 tỷ / 20.000 = 50.000 cổ phiếu, mỗi cổ phiếu lãi 1.000.
    assert found.equity[-1].equity == pytest.approx(1e9 + 50_000 * 1_000)


def test_holding_through_an_inferred_event_keeps_the_adjusted_return() -> None:
    after = (16_000.0, 16_050.0, 15_950.0, 16_000.0)
    event = action("inferred", EX_DAY, factor=0.8)
    market = world({"AAA": [FLAT, FLAT, after]}, {}, actions={"AAA": [event]})

    found = buy_and_hold(market, ["AAA"], config=SimulationConfig(), cost=FREE)

    assert found.equity[-1].equity == pytest.approx(1e9)
    assert found.approximate


def test_a_symbol_locked_at_the_ceiling_is_bought_later() -> None:
    locked = (21_400.0,) * 4
    later = (21_500.0, 21_550.0, 21_450.0, 21_500.0)
    market = world({"AAA": [FLAT, locked, later, later]}, {})

    found = buy_and_hold(market, ["AAA"], config=SimulationConfig(), cost=FREE)

    assert [point.invested for point in found.equity[:2]] == [0, 0]
    assert found.equity[2].invested > 0


def prices(*rows: tuple[int, float, float]) -> pd.DataFrame:
    """(phiên thứ mấy, mở cửa, đóng cửa)."""
    return pd.DataFrame(
        {
            "date": pd.to_datetime([DAYS[i] for i, _, _ in rows]),
            "open": [item[1] for item in rows],
            "close": [item[2] for item in rows],
        }
    )


def test_the_fund_lists_missing_days_and_never_fills_them() -> None:
    table = prices((0, 9.0, 9.5), (1, 10.0, 10.5), (3, 11.0, 12.0))

    found = hold_index(table, DAYS, capital=1_000.0, cost=FREE)

    # Mua ở giá mở cửa phiên 1 là 10, cuối kỳ 12: 1.000 × 12 / 10.
    assert found.missing == (DAYS[2],)
    assert [point.day for point in found.equity] == [DAYS[0], DAYS[1], DAYS[3]]
    assert [point.equity for point in found.equity] == pytest.approx([1_000.0, 1_050.0, 1_200.0])


def test_the_fund_starts_on_its_first_known_day() -> None:
    found = hold_index(prices((2, 10.0, 11.0), (3, 11.0, 12.0)), DAYS, capital=100.0, cost=FREE)

    assert found.missing == (DAYS[0], DAYS[1])
    assert found.equity[-1].equity == pytest.approx(120.0)


def test_missing_days_are_grouped_by_session_not_by_calendar() -> None:
    # Thứ Hai 2024-01-01 đến thứ Tư 2024-01-10; thứ Sáu và thứ Hai liền nhau vì là hai phiên kề.
    days = weekdays(DAYS[0], 8)

    found = missing_ranges(days, [days[1], days[4], days[5], days[7]])

    assert found == [(days[1], days[1], 1), (days[4], days[5], 2), (days[7], days[7], 1)]
    assert missing_ranges(days, []) == []


def test_no_price_at_all_gives_no_benchmark() -> None:
    found = hold_index(prices(), DAYS, capital=100.0, cost=FREE)

    assert (found.equity, found.missing) == ((), tuple(DAYS))
