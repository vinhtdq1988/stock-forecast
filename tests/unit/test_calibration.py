"""Khớp nhiệt độ và độ lệch từng lớp (FR-032)."""

import numpy as np
import pytest

from stock_analysis.backtest.calibration import calibrate_points, fit_calibration, points_ece
from stock_analysis.core.learned import Calibration, apply_calibration


def simulated(known: Calibration, n: int = 40_000) -> tuple[np.ndarray, np.ndarray]:
    """Điểm thô ngẫu nhiên, nhãn sinh đúng theo điểm đã hiệu chỉnh bằng `known`."""
    rng = np.random.default_rng(5)
    points = rng.dirichlet((3, 3, 3), n)
    true = calibrate_points(points, known)
    truth = (rng.random((n, 1)) > true.cumsum(axis=1)[:, :2]).sum(axis=1)
    return points, truth


def test_known_temperature_and_biases_are_recovered() -> None:
    known = Calibration(temperature=2.0, bias_up=0.5, bias_down=-0.4)
    points, truth = simulated(known)

    found, note = fit_calibration(points, truth, min_samples=500)

    assert note == ""
    assert found is not None
    assert found.temperature == pytest.approx(2.0, abs=0.15)
    assert found.bias_up == pytest.approx(0.5, abs=0.05)
    assert found.bias_down == pytest.approx(-0.4, abs=0.05)
    assert fit_calibration(points, truth, min_samples=500) == (found, note)


def test_class_shares_move_to_the_observed_ones() -> None:
    # Điểm thô luôn đều nhau, còn nhãn thật có 60% đi ngang: chỉ nhiệt độ thì không dịch được.
    points = np.full((1000, 3), 1 / 3)
    truth = np.repeat([0, 1, 2], [250, 600, 150])

    found, _ = fit_calibration(points, truth, min_samples=500)

    assert found is not None
    assert calibrate_points(points, found)[0] == pytest.approx([0.25, 0.60, 0.15], abs=0.005)


def test_a_missing_class_and_a_useless_score_stay_finite() -> None:
    points = np.random.default_rng(1).dirichlet((3, 3, 3), 800)

    found, _ = fit_calibration(points, np.repeat([0, 1], 400), min_samples=500)

    assert found is not None
    assert 0.05 <= found.temperature <= 20
    assert np.isfinite(calibrate_points(points, found)).all()


def test_too_few_samples_are_left_uncalibrated_with_a_reason() -> None:
    found, note = fit_calibration(np.full((499, 3), 1 / 3), np.zeros(499, int), min_samples=500)

    assert found is None
    assert "499" in note
    assert "500" in note


def test_the_table_form_equals_the_single_forecast_form() -> None:
    points = np.random.default_rng(2).dirichlet((1, 1, 1), 50)
    known = Calibration(temperature=0.7, bias_up=0.3, bias_down=-0.9)

    found = calibrate_points(points, known)

    for row, expected in zip(found, points, strict=True):
        assert row == pytest.approx(apply_calibration(tuple(expected), known), abs=1e-12)
    assert calibrate_points(points, None) is points


def test_ece_matches_a_hand_calculation() -> None:
    points = np.array([[0.62, 0.2, 0.18], [0.66, 0.2, 0.14], [0.1, 0.42, 0.48], [0.1, 0.44, 0.46]])
    truth = np.array([0, 1, 2, 2])

    # Nhóm 0,6: |0,5 − 0,64| = 0,14. Nhóm 0,4: |1 − 0,47| = 0,53. Mỗi nhóm nặng một nửa.
    assert points_ece(truth, points) == pytest.approx(0.335)
