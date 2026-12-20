"""Đỉnh và đáy chỉ dùng được sau `swing_window` phiên xác nhận."""

import numpy as np

from stock_analysis.analyzers.swings import swing_highs, swing_lows

VALUES = np.array([1, 2, 3, 9, 3, 2, 1, 2, 3, 2, 1], dtype="float64")


def test_highs_and_lows_are_the_extremes_of_their_window() -> None:
    assert swing_highs(VALUES, 2) == [3, 8]
    assert swing_lows(VALUES, 2) == [6]


def test_a_swing_appears_only_after_the_window_has_passed() -> None:
    assert swing_highs(VALUES[:5], 2) == []
    assert swing_highs(VALUES[:6], 2) == [3]


def test_a_flat_top_counts_once_and_a_flat_series_never() -> None:
    flat_top = np.array([1, 2, 5, 5, 2, 1, 1], dtype="float64")

    assert swing_highs(flat_top, 2) == [2]
    assert swing_highs(np.full(20, 7.0), 3) == []
    assert swing_lows(np.full(20, 7.0), 3) == []


def test_a_series_shorter_than_the_window_has_none() -> None:
    assert swing_highs(VALUES[:3], 5) == []
