"""Ghi thẳng một promotion vào kho, không qua cổng promotion."""

from collections.abc import Mapping
from datetime import date
from typing import Any

from stock_analysis.cli.composition import AppContext
from stock_analysis.core.challenger import (
    Challenger,
    ChallengerEvent,
    ChallengerEventKind,
    ConditionResult,
    Promotion,
)
from stock_analysis.core.models import Experiment

OVERLAY: dict[str, Any] = {"aggregator": {"p_min": 0.5}}


def promote(
    base: AppContext,
    effective: date,
    *,
    overlay: Mapping[str, Any] | None = None,
    spec: str | None = None,
    name: str = "thu",
) -> str:
    """Đưa `overlay` lên làm champion từ phiên `effective`; trả spec của champion mới.

    `spec` khác spec thật thì giả như cấu hình gốc đã đổi sau promotion.
    """
    chosen = dict(OVERLAY if overlay is None else overlay)
    found = spec or base.with_overlay(chosen).model_spec_version
    now = base.clock.now()
    experiment = Experiment(
        experiment_id=name, registered_at=now, hypothesis="h", success_criteria="c"
    )
    base.repository.create_experiment(experiment)

    def event(kind: ChallengerEventKind) -> ChallengerEvent:
        return ChallengerEvent(
            model_spec_version=found, experiment_id=name, kind=kind, actor="vinh", at=now
        )

    base.repository.save_challenger(
        Challenger(model_spec_version=found, experiment_id=name, overlay=chosen, created_at=now),
        event("opened"),
    )
    base.repository.save_promotion(
        Promotion(
            old_spec=base.model_spec_version,
            new_spec=found,
            experiment_id=name,
            overlay=chosen,
            conditions=(ConditionResult(name="backtest", passed=True, detail="đạt"),),
            approver="vinh",
            note="thử",
            at=now,
            effective_from=effective,
        ),
        experiment,
        event("promoted"),
    )
    return found
