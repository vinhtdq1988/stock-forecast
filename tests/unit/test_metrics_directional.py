"""Tỷ lệ đúng hướng, độ phủ và tỷ lệ nền (FR-030). 0 là tăng, 1 đi ngang, 2 giảm."""

import numpy as np
import pytest

from stock_analysis.backtest.metrics_classification import confusion_matrix
from stock_analysis.backtest.metrics_directional import directional

UP, SIDE, DOWN = 0, 1, 2


def of(truth: list[int], predicted: list[int]) -> dict[str, float | None]:
    return directional(confusion_matrix(np.array(truth), np.array(predicted)))


def test_the_base_rate_follows_the_mix_of_predicted_directions() -> None:
    # Ví dụ ở F7.02: 60% dự báo có hướng là tăng, nhãn tăng 25%, nhãn giảm 22%.
    truth = [UP] * 25 + [DOWN] * 22 + [SIDE] * 53
    predicted = [UP] * 30 + [DOWN] * 20 + [SIDE] * 50

    found = of(truth, predicted)

    assert found["coverage"] == pytest.approx(0.5)
    assert found["base_rate"] == pytest.approx(0.238)


def test_the_hit_rate_counts_only_up_and_down_forecasts() -> None:
    found = of([UP, DOWN, SIDE, UP, DOWN], [UP, DOWN, SIDE, DOWN, SIDE])

    assert found["hit_rate"] == pytest.approx(2 / 3)
    assert found["hit_rate"] is not None
    assert found["base_rate"] is not None
    assert found["diff"] == pytest.approx(found["hit_rate"] - found["base_rate"])


def test_a_rise_that_stays_under_the_threshold_is_wrong() -> None:
    # Giá tăng nhưng chưa vượt ngưỡng nên nhãn thực là đi ngang.
    found = of([SIDE, UP], [UP, UP])

    assert found["hit_rate"] == pytest.approx(0.5)


def test_without_a_direction_nothing_can_be_computed() -> None:
    found = of([UP, DOWN], [SIDE, SIDE])

    assert found == {"coverage": 0.0, "hit_rate": None, "base_rate": None, "diff": None}


def test_without_forecasts_even_coverage_is_empty() -> None:
    assert of([], [])["coverage"] is None
