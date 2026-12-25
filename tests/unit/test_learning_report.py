"""Báo cáo `learning_report.md` (FR-034)."""

from typing import Any

import pytest

from stock_analysis.reporting import disclaimer
from stock_analysis.reporting.learning_report import render_learning_report

METRICS: dict[str, Any] = {
    "horizons": {
        "h5": {
            "n_days": 400,
            "n_effective": 80.0,
            "brier_equal": 0.6712,
            "brier_learned_raw": 0.6655,
            "brier_learned": 0.6511,
            "gain": {"value": 0.0201, "ci": [0.0042, 0.0355]},
            "gain_weights": {"value": 0.0057, "ci": [-0.001, 0.012]},
            "ece_before": 0.0812,
            "ece_after": 0.0234,
        },
        "h20": {
            "n_days": 0,
            "n_effective": 0.0,
            "brier_equal": None,
            "brier_learned_raw": None,
            "brier_learned": None,
            "gain": {"value": None, "ci": None},
            "gain_weights": {"value": None, "ci": None},
            "ece_before": None,
            "ece_after": None,
        },
    },
    "steps": [
        {
            "cutoff": "2020-01-02",
            "outcome": "insufficient",
            "applied": False,
            "detail": "Chưa có nhãn nào được phép dùng để học",
            "state_id": None,
            "weights": {},
        },
        {
            "cutoff": "2021-03-04",
            "outcome": "candidate",
            "applied": True,
            "detail": "Đạt mọi rào chắn",
            "state_id": "abcd",
            "weights": {"h5": {"trend": 0.55, "momentum": 0.45}},
        },
        {
            "cutoff": "2021-04-01",
            "outcome": "rejected",
            "applied": False,
            "detail": "Không đạt: ece (h5)",
            "state_id": "efgh",
            "weights": {"h5": {"trend": 0.6, "momentum": 0.4}},
        },
    ],
}


def render(**changes: Any) -> str:
    values: dict[str, Any] = {
        "run_id": "run-1",
        "experiment_id": "phase2",
        "warnings": ["Cảnh báo bắt buộc"],
    }
    return render_learning_report(METRICS, **{**values, **changes})


def test_the_comparison_with_equal_weights_has_an_interval() -> None:
    text = render()

    assert "trọng số đều" in text
    assert "0.0201 [0.0042; 0.0355]" in text
    assert "0.0057 [-0.0010; 0.0120]" in text


def test_calibration_error_and_effective_samples_are_shown() -> None:
    text = render()

    assert "0.0812" in text
    assert "0.0234" in text
    assert "80.0" in text
    assert "không tính được" in text  # khung chưa có trạng thái nào được dùng


def test_the_history_of_weights_lists_every_refit() -> None:
    text = render()

    for piece in ("2020-01-02", "2021-03-04", "momentum 0.450, trend 0.550", "Không đạt: ece (h5)"):
        assert piece in text


def test_the_automatic_approval_and_the_limits_are_stated() -> None:
    text = render()

    assert "tự áp dụng vì backtest không có người duyệt" in text
    assert "Cảnh báo bắt buộc" in text
    assert disclaimer.VIETNAMESE in text
    assert disclaimer.ENGLISH in text


def test_a_report_without_the_required_warnings_is_refused() -> None:
    with pytest.raises(ValueError, match="cảnh báo"):
        render(warnings=[])
