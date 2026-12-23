"""`ReconcileResult` và `ReconcileRow`: bất biến, cấm trường lạ, kết luận chỉ có ba giá trị."""

from datetime import date
from typing import Any

import pytest
from pydantic import ValidationError

from stock_analysis.core.models import ReconcileResult, ReconcileRow


def row() -> ReconcileRow:
    return ReconcileRow(
        day=date(2026, 12, 1),
        close_a=100.0,
        close_b=101.0,
        volume_a=1000.0,
        volume_b=1000.0,
        close_rel_diff=0.01,
        volume_rel_diff=0.0,
    )


def result(**changes: Any) -> ReconcileResult:
    values: dict[str, Any] = {
        "symbol": "VCB",
        "source_a": "csv_cafef",
        "source_b": "backup",
        "date_from": date(2026, 12, 1),
        "date_to": date(2026, 12, 5),
        "sessions": 5,
        "compared": 5,
        "only_a": 0,
        "only_b": 0,
        "close_mismatch": 1,
        "volume_mismatch": 0,
        "missing_rate": 0.0,
        "mismatch_rate": 0.2,
        "verdict": "FAIL",
        "worst": (row(),),
        "thresholds": {"close_rel_tol": 0.005},
    }
    values.update(changes)
    return ReconcileResult(**values)


def test_a_valid_result_is_built() -> None:
    assert result().verdict == "FAIL"
    assert result().worst[0].day == date(2026, 12, 1)


@pytest.mark.parametrize("verdict", ["PASS", "FAIL", "NO_DATA"])
def test_the_three_verdicts_are_accepted(verdict: str) -> None:
    assert result(verdict=verdict).verdict == verdict


def test_an_unknown_verdict_is_rejected() -> None:
    with pytest.raises(ValidationError):
        result(verdict="MAYBE")


def test_a_result_is_immutable() -> None:
    with pytest.raises(ValidationError):
        result().verdict = "PASS"


def test_a_row_is_immutable() -> None:
    with pytest.raises(ValidationError):
        row().close_a = 1.0


def test_unknown_fields_are_rejected() -> None:
    with pytest.raises(ValidationError):
        result(extra=1)


def test_negative_counts_are_rejected() -> None:
    with pytest.raises(ValidationError):
        result(only_a=-1)
