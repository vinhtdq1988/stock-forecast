"""Hai đỉnh, hai đáy: chỉ tính sau khi phá đường cổ, chỉ dùng swing đã xác nhận."""

import numpy as np

from stock_analysis.analyzers.price_patterns import price_patterns
from stock_analysis.config.schema import PatternsParams

PARAMS = PatternsParams(swing_window=2)
# Hai đỉnh 120 và 121, đáy giữa 100 (đường cổ).
TOP: list[float] = [100, 105, 120, 110, 100, 110, 121, 110, 104]


def found(closes: list[float], params: PatternsParams = PARAMS) -> list[str]:
    values = np.array(closes, dtype=float)
    return price_patterns(values, values, values, params)


def test_a_double_top_counts_only_when_the_neckline_breaks() -> None:
    assert found(TOP) == []
    assert found([*TOP, 99]) == ["PRICE_DOUBLE_TOP"]
    # Chỉ ở phiên phá đầu tiên.
    assert found([*TOP, 99, 98]) == []


def test_a_double_bottom_mirrors_the_top() -> None:
    mirrored = [200 - value for value in TOP]

    assert found([*mirrored, 101]) == ["PRICE_DOUBLE_BOTTOM"]


def test_peaks_further_apart_than_the_tolerance_do_not_count() -> None:
    assert found([*TOP, 99], PatternsParams(swing_window=2, peak_tolerance=0.001)) == []


def test_an_unconfirmed_second_peak_is_not_used() -> None:
    # Đỉnh thứ hai chỉ có một phiên phía sau nên chưa xác nhận với cửa sổ 2.
    assert found([100, 105, 120, 110, 100, 110, 121, 99]) == []
