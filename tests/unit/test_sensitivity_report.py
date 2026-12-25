"""Báo cáo `sensitivity.md`: bảng, cảnh báo, số biến thể và tuyên bố miễn trừ."""

from typing import Any

import pytest

from stock_analysis.reporting import disclaimer
from stock_analysis.reporting.sensitivity_report import render_sensitivity_report

WARNINGS = ["Điểm tin cậy chưa được hiệu chỉnh."]
METRICS = {"brier": 0.6, "balanced_accuracy": 0.45, "hit_rate": None}


def sensitivity() -> dict[str, Any]:
    return {
        "analyzer": "trend",
        "metric": "balanced_accuracy",
        "grid": {"fast": [10, 20]},
        "in_sample": ["2020M01"],
        "out_of_sample": ["2020M02"],
        "horizons": {
            "h5": {
                "points": [
                    {"params": {"fast": 10}, "in_sample": METRICS, "out_of_sample": METRICS},
                    {"params": {"fast": 20}, "in_sample": METRICS, "out_of_sample": METRICS},
                ],
                "best": {"fast": 10},
                "stable_share": 0.5,
                "warnings": ["trong mẫu hơn hẳn ngoài mẫu (chênh 0.100)"],
            }
        },
    }


def render(**changes: Any) -> str:
    arguments: dict[str, Any] = {
        "run_id": "run-1",
        "experiment_id": "exp-1",
        "n_variants": 3,
        "n_variants_total": 8,
        "warnings": WARNINGS,
    }
    return render_sensitivity_report(sensitivity(), **(arguments | changes))


def test_the_report_has_the_table_the_warnings_and_the_variant_count() -> None:
    text = render()

    assert "## Khung h5" in text
    assert "fast=10" in text
    assert "fast=20" in text
    assert "0.450" in text
    assert "trong mẫu hơn hẳn ngoài mẫu" in text
    assert "n_variants` = 3" in text
    assert "2020M02" in text
    assert WARNINGS[0] in text
    assert disclaimer.VIETNAMESE in text
    assert disclaimer.ENGLISH in text


def test_the_report_without_the_warning_block_fails() -> None:
    with pytest.raises(ValueError, match="cảnh báo"):
        render(warnings=[])
