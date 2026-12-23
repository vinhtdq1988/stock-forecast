"""`ScoredForecast` và `ScorecardSnapshot`: bất biến, cấm trường lạ, khung `payload` (FR-019)."""

from datetime import UTC, date, datetime
from typing import Any

import pytest
from pydantic import ValidationError

from stock_analysis.core.models import (
    BaselineOutcome,
    Forecast,
    ForecastOutcome,
    LabelRule,
    ScorecardSnapshot,
    ScoredForecast,
)

AS_OF = date(2024, 6, 28)
NOW = datetime(2024, 7, 12, 22, 0, tzinfo=UTC)


def forecast() -> Forecast:
    return Forecast(
        symbol="MBB",
        as_of_date=AS_OF,
        horizon="h5",
        p_up=0.5,
        p_side=0.3,
        p_down=0.2,
        label="UP",
        uncertain=False,
        confidence=0.4,
        agreement=1.0,
        aggregator_id="weighted_vote",
        label_rule=LabelRule(method="atr", horizon_sessions=5, thr=0.02),
        ref_close=20_000.0,
        data_cutoff=AS_OF,
        forecast_id="forecast-1",
    )


def outcome() -> ForecastOutcome:
    return ForecastOutcome(
        outcome_id="o-1",
        forecast_id="forecast-1",
        status="ok",
        actual="UP",
        hit=True,
        directional_hit=True,
        brier=0.2,
        data_snapshot={},
        run_id="00000000-0000-4000-8000-000000000001",
        code_version="abc123",
        evaluated_at=NOW,
    )


def baseline() -> BaselineOutcome:
    return BaselineOutcome(
        baseline="majority", predicted_label="UP", p_up=1.0, p_side=0.0, p_down=0.0
    )


def snapshot(**changes: Any) -> ScorecardSnapshot:
    values: dict[str, Any] = {
        "data_day": AS_OF,
        "model_spec_version": "spec00000001",
        "backtest_run_id": None,
        "outcomes_digest": "d" * 16,
        "payload": {"cells": [], "band_reason": "no_backtest"},
        "run_id": "00000000-0000-4000-8000-000000000002",
        "code_version": "abc123",
        "created_at": NOW,
    }
    return ScorecardSnapshot.model_validate({**values, **changes})


def test_a_scored_forecast_keeps_forecast_outcome_baselines_and_signals() -> None:
    row = ScoredForecast(forecast=forecast(), outcome=outcome(), baselines=(baseline(),))

    assert row.forecast.forecast_id == row.outcome.forecast_id == "forecast-1"
    assert [item.baseline for item in row.baselines] == ["majority"]
    assert row.signals == ()


def test_a_scored_forecast_is_immutable_and_rejects_unknown_fields() -> None:
    row = ScoredForecast(forecast=forecast(), outcome=outcome())

    with pytest.raises(ValidationError):
        row.outcome = outcome()
    with pytest.raises(ValidationError):
        ScoredForecast.model_validate({"forecast": forecast(), "outcome": outcome(), "extra": 1})


def test_the_outcome_must_belong_to_the_forecast() -> None:
    other = outcome().model_copy(update={"forecast_id": "forecast-2"})

    with pytest.raises(ValidationError, match="forecast"):
        ScoredForecast(forecast=forecast(), outcome=other)


def test_a_snapshot_keeps_its_payload_and_has_no_id_until_saved() -> None:
    item = snapshot()

    assert item.snapshot_id is None
    assert item.payload["cells"] == []
    assert item.backtest_run_id is None


def test_a_snapshot_is_immutable_and_rejects_unknown_fields() -> None:
    item = snapshot()

    with pytest.raises(ValidationError):
        item.payload = {"cells": []}
    with pytest.raises(ValidationError):
        snapshot(surprise=1)


def test_the_payload_must_have_a_list_of_cells() -> None:
    with pytest.raises(ValidationError, match="cells"):
        snapshot(payload={})
    with pytest.raises(ValidationError, match="cells"):
        snapshot(payload={"cells": "x"})


@pytest.mark.parametrize("field", ["model_spec_version", "outcomes_digest", "code_version"])
def test_empty_identity_fields_are_rejected(field: str) -> None:
    with pytest.raises(ValidationError):
        snapshot(**{field: ""})


def test_the_creation_time_needs_a_time_zone() -> None:
    with pytest.raises(ValidationError):
        snapshot(created_at=datetime(2024, 7, 12, 22, 0))  # noqa: DTZ001 - cố ý thiếu múi giờ
