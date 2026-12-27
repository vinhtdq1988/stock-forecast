"""Khối lượng được phép mua, cắt lỗ và chốt lời (spec 004, tiêu chí 7, 9–14)."""

from dataclasses import replace

import pytest

from stock_analysis.backtest.simulation import SimulationResult
from stock_analysis.backtest.simulation_risk import (
    exit_in_session,
    limit_order,
    share_cash,
    share_sectors,
    stop_price,
    true_atr,
)
from stock_analysis.config.schema import SimulationConfig
from tests.unit.test_simulation import (
    EX_DAY,
    FLAT,
    Prices,
    action,
    reasons,
    run,
    world,
)

NAMES = ("AAA", "BBB")


def held(*rows: Prices, before: int = 4, **options: object) -> tuple[SimulationResult, list]:
    """Mua 10.000 cổ phiếu ở phiên 1, giá 20.000, ATR 200 nên cắt lỗ ở 19.600."""
    market = world(
        {"AAA": [FLAT] * before + list(rows)},
        {"AAA": {0: "UP"}},
        **options,  # type: ignore[arg-type]  # **dict có kiểu rộng
    )
    return run(market), list(market.sessions)


# --- khối lượng được phép mua ---------------------------------------------------------------------


def test_an_order_is_cut_to_the_liquidity_share() -> None:
    # 5% của 1 tỷ = 50 triệu.
    assert limit_order(
        200e6, equity=1e9, average_value=1e9, liquidity_share=0.05, max_weight=0.2
    ) == (pytest.approx(50e6), ("liquidity",))


def test_an_order_is_cut_to_the_symbol_weight() -> None:
    assert limit_order(
        500e6, equity=1e9, average_value=1e12, liquidity_share=0.05, max_weight=0.2
    ) == (pytest.approx(200e6), ("symbol_weight",))


def test_an_order_exactly_at_the_limits_is_untouched() -> None:
    assert limit_order(
        200e6, equity=1e9, average_value=4e9, liquidity_share=0.05, max_weight=0.2
    ) == (200e6, ())


def test_unknown_liquidity_drops_the_order() -> None:
    assert limit_order(
        200e6, equity=1e9, average_value=None, liquidity_share=0.05, max_weight=0.2
    ) == (0.0, ("no_liquidity_data",))


def test_sector_room_counts_what_is_already_held() -> None:
    # Ngành bank đang giữ 300 triệu, trần 400 triệu: còn 100 triệu chia cho 150 + 50.
    values, reduced = share_sectors(
        {"AAA": 150e6, "BBB": 50e6, "CCC": 90e6},
        sectors={"AAA": "bank", "BBB": "bank", "CCC": "retail"},
        held={"bank": 300e6},
        equity=1e9,
        max_weight=0.4,
    )

    assert values == pytest.approx({"AAA": 75e6, "BBB": 25e6, "CCC": 90e6})
    assert reduced == {"AAA", "BBB"}


def test_a_full_sector_leaves_nothing() -> None:
    values, reduced = share_sectors(
        {"AAA": 1e6}, sectors={"AAA": "bank"}, held={"bank": 500e6}, equity=1e9, max_weight=0.4
    )

    assert (values, reduced) == ({"AAA": 0.0}, {"AAA"})


def test_cash_is_shared_by_the_same_ratio() -> None:
    assert share_cash({"AAA": 300.0, "BBB": 100.0}, 200.0) == (
        {"AAA": pytest.approx(150.0), "BBB": pytest.approx(50.0)},
        True,
    )
    assert share_cash({"AAA": 100.0}, 100.0) == ({"AAA": 100.0}, False)


def test_the_average_value_only_uses_data_up_to_the_signal() -> None:
    # Thanh khoản khởi động: 20.000 × 10.000 = 200 triệu mỗi phiên, 5% là 10 triệu = 500 cổ phiếu.
    small = world({"AAA": [FLAT] * 3}, {"AAA": {0: "UP"}}, volume=10_000)
    busier = (40_000.0,) * 4
    later = world({"AAA": [FLAT, FLAT, busier]}, {"AAA": {0: "UP"}}, volume=10_000)

    for market in (small, later):
        assert market.days["AAA"][market.sessions[0]].average_value == pytest.approx(200e6)
        first = run(market).orders[0]
        assert (first.shares, first.reason) == (500, "symbol_weight,liquidity")


def test_a_sell_cut_by_liquidity_is_counted() -> None:
    # Giá trị giao dịch chỉ còn một phần nhỏ sau khi mua, nên phải bán làm nhiều phiên.
    market = world({"AAA": [FLAT] * 14}, {"AAA": {0: "UP"}}, volume=10_000)
    quiet = {
        day: replace(bar, average_value=80e6) if day > market.sessions[1] else bar
        for day, bar in market.days["AAA"].items()
    }

    result = run(replace(market, days={"AAA": quiet}))

    # Mua 500 cổ phiếu; mỗi phiên bán tối đa 80 triệu × 5% / 20.000 = 200.
    sells = [(o.shares, o.reason) for o in result.orders if o.side == "sell"]
    assert sells == [(200, "liquidity"), (200, "liquidity"), (100, "expired")]
    # Một lần mua bị giảm và hai lần bán bị giảm; lần bán hết không tính.
    assert result.blocked == {"liquidity": 3, "symbol_weight": 1}


# --- cắt lỗ ---------------------------------------------------------------------------------------


def test_the_stop_is_filled_at_the_stop_price() -> None:
    result, sessions = held((19_900, 19_950, 19_500, 19_700), FLAT)

    [trade] = result.trades
    assert (trade.exit_day, trade.reason) == (sessions[4], "stop_loss")
    assert trade.pnl == pytest.approx(10_000 * (19_600 - 20_000))


def test_touching_the_stop_exactly_sells() -> None:
    result, _ = held((19_900, 19_950, 19_600, 19_700), FLAT)

    assert result.trades[0].reason == "stop_loss"


def test_an_open_below_the_stop_is_filled_at_the_open() -> None:
    result, _ = held((19_300, 19_400, 19_200, 19_300), FLAT)

    assert result.trades[0].pnl == pytest.approx(10_000 * (19_300 - 20_000))


def test_a_stop_before_the_shares_arrive_waits_and_books_the_real_loss() -> None:
    # Phiên 2 chạm cắt lỗ nhưng hàng về ở phiên 4; giá mở cửa phiên 4 là 19.000.
    result, sessions = held(
        (19_900, 19_950, 19_500, 19_700),
        (19_400, 19_500, 19_300, 19_400),
        (19_000, 19_100, 18_900, 19_000),
        FLAT,
        before=2,
    )

    [trade] = result.trades
    assert (trade.exit_day, trade.reason) == (sessions[4], "stop_loss")
    assert trade.pnl == pytest.approx(10_000 * (19_000 - 20_000))
    assert ("sell", sessions[3], "not_settled") in reasons(result)


def test_a_stop_at_the_floor_waits_for_the_first_session_that_can_sell() -> None:
    # Phiên 4 mở ở sàn 18.600. Phiên 5 mở 17.500 (sàn 17.300) nên bán được.
    result, sessions = held((18_600,) * 4, (17_500, 17_600, 17_400, 17_500), FLAT)

    [trade] = result.trades
    assert ("sell", sessions[4], "floor") in reasons(result)
    assert trade.exit_day == sessions[5]
    assert trade.pnl == pytest.approx(10_000 * (17_500 - 20_000))


def test_the_stop_moves_with_the_ex_date_factor() -> None:
    # Hệ số 0,8: giá về 16.000, mức cắt lỗ 19.600 × 0,8 = 15.680. Giá thấp nhất 15.900 chưa chạm.
    after = (16_000.0, 16_050.0, 15_900.0, 16_000.0)
    event = action("inferred", EX_DAY, factor=0.8)
    kept, _ = held(after, after, after, before=2, actions={"AAA": [event]})
    low = (16_000.0, 16_050.0, 15_650.0, 16_000.0)
    sold, _ = held(after, after, low, after, before=2, actions={"AAA": [event]})

    assert kept.trades[0].reason == "end_of_period"
    assert sold.trades[0].reason == "stop_loss"
    # 10.000 / 0,8 = 12.500 cổ phiếu × 15.680 = 196 triệu, lỗ 4 triệu.
    assert sold.trades[0].pnl == pytest.approx(-4_000_000)


def test_both_levels_in_one_session_count_as_the_worse_one() -> None:
    config = SimulationConfig.model_validate({"risk": {"take_profit_atr": 1.0}})
    wide = (20_000, 20_500, 19_500, 20_000)
    market = world({"AAA": [FLAT] * 4 + [wide, FLAT]}, {"AAA": {0: "UP"}}, config=config)

    [trade] = run(market, config=config).trades

    assert (trade.reason, trade.pnl) == ("stop_loss", pytest.approx(-4_000_000))


@pytest.mark.parametrize(
    ("prices", "expected"),
    [
        ((100.0, 104.0, 99.0), None),
        ((100.0, 105.0, 99.0), (105.0, "take_profit")),
        ((107.0, 108.0, 106.0), (107.0, "take_profit")),
        ((100.0, 105.0, 95.0), (95.0, "stop_loss")),
        ((94.0, 105.0, 93.0), (94.0, "stop_loss")),
    ],
)
def test_the_price_of_an_exit(
    prices: tuple[float, float, float], expected: tuple[float, str] | None
) -> None:
    assert exit_in_session(*prices, stop=95.0, take=105.0) == expected


def test_take_profit_is_off_by_default() -> None:
    assert SimulationConfig().risk.take_profit_atr is None
    result, _ = held((20_000, 21_300, 19_900, 20_000), FLAT)
    assert result.trades[0].reason == "end_of_period"


def test_the_stop_price() -> None:
    assert stop_price(20_000, 200, 2.0) == 19_600


def test_atr_rescales_the_past_on_an_ex_date() -> None:
    # Biên độ 2 rồi 4: ATR 2 phiên đầu là 3. Phiên ba có hệ số 0,5: (3 × 0,5 × 1 + 2) / 2 = 1,75.
    found = true_atr(
        highs=[11.0, 12.0, 6.0],
        lows=[9.0, 8.0, 4.0],
        references=[None, 10.0, 5.0],
        factors=[1.0, 1.0, 0.5],
        sessions=2,
    )

    assert found == [None, pytest.approx(3.0), pytest.approx(1.75)]


@pytest.mark.parametrize("name", NAMES)
def test_a_position_is_never_negative(name: str) -> None:
    result = run(world({name: [FLAT] * 9}, {name: {0: "UP", 1: "DOWN", 2: "DOWN", 5: "DOWN"}}))

    assert min(point.invested for point in result.equity) >= 0
