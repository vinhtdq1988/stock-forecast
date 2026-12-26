"""Challenger có `ml_trend` trên kho giả có tự học (spec 003, US2)."""

from typing import Any

from stock_analysis.core.challenger import Challenger, ChallengerEvent
from stock_analysis.pipeline.experiments import register_experiment
from tests.helpers.backtest_world import BacktestWorld, calendar
from tests.helpers.learning_world import LEARNING

# Kho giả chỉ có hơn một năm giá nên các mức tối thiểu được hạ xuống.
ML_PARAMS: dict[str, Any] = {
    "min_train_sessions": 60,
    "calibration_sessions": 30,
    "min_class_samples": 5,
    "max_brier_excess": 10.0,
}
EXPERIMENT = "hoc-may"


def ml_overlay(**params: Any) -> dict[str, Any]:
    return {
        "analyzers": [
            {"id": "trend", "enabled": True, "weight": 1.0},
            {
                "id": "ml_trend",
                "enabled": True,
                "weight": 1.0,
                "params": {**ML_PARAMS, **params},
            },
        ],
        "learning": LEARNING,
    }


ML_OVERLAY = ml_overlay()


def open_ml_challenger(
    world: BacktestWorld, overlay: dict[str, Any] | None = None, *, name: str = EXPERIMENT
) -> str:
    """Mở một challenger từ file phủ và trả `model_spec_version` của nó."""
    overlay = ML_OVERLAY if overlay is None else overlay
    context = world.context().with_overlay(overlay)
    spec = context.model_spec_version
    now = world.clock.now()
    register_experiment(
        world.repository,
        config=context.config,
        calendar=calendar(),
        experiment_id=name,
        hypothesis="học máy tốt hơn",
        criteria="mục 11",
        now=now,
    )
    world.repository.save_config_version(context.analysis_setup().version)
    world.repository.save_challenger(
        Challenger(model_spec_version=spec, experiment_id=name, overlay=overlay, created_at=now),
        ChallengerEvent(
            model_spec_version=spec, experiment_id=name, kind="opened", actor="vinh", at=now
        ),
    )
    return spec
