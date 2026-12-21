"""Model kết quả chấm điểm: bất biến, cấm trường lạ, trạng thái hợp lệ."""

from datetime import UTC, date, datetime
from typing import Any

import pytest
from pydantic import ValidationError

from stock_analysis.core.models import (
    BaselineOutcome,
    ForecastOutcome,
    OutcomeBatch,
    SignalOutcome,
)

NOW = datetime(2026, 12, 21, 10, tzinfo=UTC)


def outcome(**changes: Any) -> ForecastOutcome:
    values: dict[str, Any] = {
        "forecast_id": "f-1",
        "status": "ok",
        "target_date": date(2024, 6, 7),
        "period_return": 0.031,
        "thr": 0.02,
        "actual": "UP",
        "hit": True,
        "directional_hit": True,
        "brier": 0.18,
        "run_id": "6b0c0b0e-2d0f-4f2e-9c53-0a7a6f1d7c11",
        "code_version": "abc1234",
        "evaluated_at": NOW,
        **changes,
    }
    return ForecastOutcome.model_validate(values)


def signal_outcome(**changes: Any) -> SignalOutcome:
    values: dict[str, Any] = {
        "signal_id": "s-1",
        "analyzer_id": "trend",
        "direction": 1,
        "hit": True,
        "directional_hit": True,
        "brier": 0.2,
        "informative": True,
        **changes,
    }
    return SignalOutcome.model_validate(values)


def baseline_outcome(**changes: Any) -> BaselineOutcome:
    values: dict[str, Any] = {
        "baseline": "majority",
        "predicted_label": "SIDEWAYS",
        "p_up": 0.0,
        "p_side": 1.0,
        "p_down": 0.0,
        "hit": 0.0,
        "directional_hit": None,
        "brier": 2.0,
        **changes,
    }
    return BaselineOutcome.model_validate(values)


@pytest.mark.parametrize("status", ["ok", "unevaluable", "suspect"])
def test_the_three_statuses_are_accepted(status: str) -> None:
    assert outcome(status=status).status == status


@pytest.mark.parametrize("status", ["pending", "failed", "OK", ""])
def test_any_other_status_is_rejected(status: str) -> None:
    with pytest.raises(ValidationError):
        outcome(status=status)


def test_models_are_immutable() -> None:
    found = outcome()

    with pytest.raises(ValidationError):
        found.status = "suspect"
    with pytest.raises(ValidationError):
        signal_outcome().hit = False
    with pytest.raises(ValidationError):
        baseline_outcome().hit = 1.0


@pytest.mark.parametrize("build", [outcome, signal_outcome, baseline_outcome])
def test_unknown_fields_are_rejected(build: Any) -> None:
    with pytest.raises(ValidationError):
        build(surprise=1)


def test_the_provenance_and_the_link_to_the_old_row_are_optional() -> None:
    found = outcome()

    assert found.supersedes is None
    assert found.outcome_id is None
    assert found.code_dirty is False
    assert found.data_snapshot == {}


def test_an_unevaluable_outcome_may_have_no_numbers() -> None:
    found = outcome(
        status="unevaluable",
        reason="Mã tạm ngừng",
        target_date=None,
        period_return=None,
        thr=None,
        actual=None,
        hit=None,
        directional_hit=None,
        brier=None,
    )

    assert found.reason == "Mã tạm ngừng"
    assert found.actual is None


def test_an_unknown_actual_label_is_rejected() -> None:
    with pytest.raises(ValidationError):
        outcome(actual="FLAT")


def test_a_baseline_must_be_one_of_the_five() -> None:
    with pytest.raises(ValidationError):
        baseline_outcome(baseline="oracle")


def test_the_random_baseline_has_no_label_and_a_fractional_hit() -> None:
    found = baseline_outcome(
        baseline="random",
        predicted_label=None,
        p_up=0.3,
        p_side=0.5,
        p_down=0.2,
        hit=0.5,
        directional_hit=0.4,
    )

    assert found.predicted_label is None
    assert found.hit == 0.5


def test_baseline_shares_must_sum_to_one() -> None:
    with pytest.raises(ValidationError):
        baseline_outcome(p_up=0.5, p_side=0.5, p_down=0.5)


def test_a_batch_groups_the_outcome_signals_and_baselines() -> None:
    batch = OutcomeBatch(
        outcome=outcome(),
        signals=(signal_outcome(),),
        baselines=(baseline_outcome(),),
    )

    assert batch.outcome.forecast_id == "f-1"
    assert [s.signal_id for s in batch.signals] == ["s-1"]
    with pytest.raises(ValidationError):
        batch.signals = ()
