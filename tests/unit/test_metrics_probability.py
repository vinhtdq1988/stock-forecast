"""Brier, log-loss, ECE và biểu đồ độ tin cậy so với tính tay."""

import math

import numpy as np
import pytest

from stock_analysis.backtest.metrics_probability import (
    brier_rows,
    calibration_bins,
    expected_calibration_error,
    log_loss_rows,
)

TRUTH = np.array([0, 1])
POINTS = np.array([[0.5, 0.3, 0.2], [0.2, 0.2, 0.6]])
PREDICTED = np.array([0, 2])


def test_brier_is_the_squared_distance_over_the_three_classes() -> None:
    assert brier_rows(TRUTH, POINTS).tolist() == pytest.approx([0.38, 1.04])


def test_log_loss_uses_the_point_of_the_true_class() -> None:
    assert log_loss_rows(TRUTH, POINTS).tolist() == pytest.approx([-math.log(0.5), -math.log(0.2)])


def test_a_true_class_with_no_points_keeps_log_loss_finite() -> None:
    found = log_loss_rows(np.array([2]), np.array([[1.0, 0.0, 0.0]]))

    assert found.tolist() == pytest.approx([-math.log(1e-6)])


def test_bins_compare_the_top_point_with_the_hit_rate() -> None:
    bins = calibration_bins(TRUTH, POINTS, PREDICTED)

    assert bins == [
        {"low": 0.5, "high": 0.6, "n": 1, "confidence": 0.5, "accuracy": 1.0},
        {"low": 0.6, "high": 0.7, "n": 1, "confidence": 0.6, "accuracy": 0.0},
    ]
    assert expected_calibration_error(bins) == pytest.approx(0.5 * 0.5 + 0.5 * 0.6)


def test_the_top_point_decides_the_bin_even_when_the_forecast_is_uncertain() -> None:
    # Dự báo “không chắc chắn” có điểm cao nhất 0,51 nằm ở nhóm 0,5–0,6, không theo độ tin cậy
    # đã bị chặn ở p_min.
    [found] = calibration_bins(np.array([0]), np.array([[0.51, 0.29, 0.2]]), np.array([0]))

    assert (found["low"], found["high"]) == (0.5, 0.6)


def test_a_point_of_one_is_in_the_last_bin() -> None:
    [found] = calibration_bins(np.array([0]), np.array([[1.0, 0.0, 0.0]]), np.array([0]))

    assert (found["low"], found["high"]) == (0.9, 1.0)


def test_nothing_to_score_has_no_error() -> None:
    assert expected_calibration_error([]) is None
