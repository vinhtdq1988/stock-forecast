"""Mô hình nến trên nến tính tay. Mỗi nến là (mở, cao, thấp, đóng)."""

import numpy as np
import pytest

from stock_analysis.analyzers.candles import candle_patterns
from stock_analysis.config.schema import PatternsParams

PARAMS = PatternsParams()
Bar = tuple[float, float, float, float]


def arrays(bars: tuple[Bar, ...] | list[Bar]) -> list[np.ndarray]:
    """Bốn mảng mở, cao, thấp, đóng."""
    return list(np.array(bars, dtype=float).T)


def codes(*bars: Bar) -> set[str]:
    opens, highs, lows, closes = arrays(bars)
    return {code for code, _ in candle_patterns(opens, highs, lows, closes, PARAMS)}


DOWN: Bar = (105, 106, 99, 100)
UP: Bar = (100, 106, 99, 105)


@pytest.mark.parametrize(
    ("before", "bar", "code"),
    [
        (DOWN, (99, 108, 98, 107), "CANDLE_ENGULFING_BULL"),
        (UP, (106, 107, 98, 99), "CANDLE_ENGULFING_BEAR"),
        (DOWN, (101, 104, 100, 103), "CANDLE_HARAMI_BULL"),
        (UP, (104, 105, 101, 102), "CANDLE_HARAMI_BEAR"),
    ],
)
def test_two_candle_patterns(before: Bar, bar: Bar, code: str) -> None:
    assert code in codes(before, bar)


def test_a_body_that_does_not_cover_the_old_body_is_not_engulfing() -> None:
    assert "CANDLE_ENGULFING_BULL" not in codes(DOWN, (101, 108, 100, 107))


def test_long_shadows_on_both_sides_are_neither_hammer_nor_shooting_star() -> None:
    # Biên độ 10, thân 1, bóng dưới 4, bóng trên 5: cả hai bóng đều dài.
    assert not codes((104, 110, 100, 105)) & {"CANDLE_HAMMER", "CANDLE_SHOOTING_STAR"}


def test_hammer_shooting_star_and_doji() -> None:
    # Biên độ 10, thân 2, bóng dưới 7, bóng trên 1.
    assert codes((107, 110, 100, 109)) == {"CANDLE_HAMMER"}
    assert codes((101, 110, 100, 103)) == {"CANDLE_SHOOTING_STAR"}
    assert "CANDLE_DOJI" in codes((105, 110, 100, 105.5))
    # Bóng dưới 3 < 2 × thân 2: không phải búa.
    assert "CANDLE_HAMMER" not in codes((103, 110, 100, 105))


def test_morning_and_evening_star() -> None:
    small: Bar = (99, 100, 97, 98.5)

    assert "CANDLE_MORNING_STAR" in codes(DOWN, small, (99, 105, 98, 104))
    assert "CANDLE_EVENING_STAR" in codes(UP, (106, 108, 105, 106.5), (105, 106, 99, 100))
    # Đóng không quá giữa thân nến đầu (102,5).
    assert "CANDLE_MORNING_STAR" not in codes(DOWN, small, (99, 103, 98, 102))


def test_only_bars_up_to_t_are_read() -> None:
    bars = [DOWN, (99, 108, 98, 107), (1, 500, 1, 400)]

    opens, highs, lows, closes = arrays(bars)
    cut = candle_patterns(opens[:2], highs[:2], lows[:2], closes[:2], PARAMS)
    assert cut == [("CANDLE_ENGULFING_BULL", 2)]
