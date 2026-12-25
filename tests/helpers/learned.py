"""Trạng thái học và sự kiện mẫu cho test của US6."""

from datetime import UTC, date, datetime, timedelta
from typing import Any

from stock_analysis.core.learned import Calibration, LearnedParams, LearnedState, StateEvent

START = datetime(2024, 6, 1, 8, 0, tzinfo=UTC)
ANALYZERS = ("trend", "momentum", "volatility_breakout")


def params(*weights: float, calibration: Calibration | None = None) -> LearnedParams:
    chosen = weights or (0.5, 0.3, 0.2)
    return LearnedParams(
        weights=dict(zip(ANALYZERS, chosen, strict=True)),
        calibration=calibration,
        skills={},
        n_samples=900,
        n_effective=60.0,
    )


def state(name: str, **changes: Any) -> LearnedState:
    values: dict[str, Any] = {
        "state_id": name,
        "model_spec_version": "spec",
        "parent_id": None,
        "cutoff": date(2024, 5, 31),
        "params": {
            "h5": params(0.6, 0.2, 0.2, calibration=Calibration(temperature=1.5, bias_up=0.2)),
            "h20": params(0.2, 0.6, 0.2),
        },
        "guards": (),
        "data_fingerprint": f"data-{name}",
        "n_samples": 1800,
        "run_id": "run",
        "code_version": "code",
        "created_at": START,
    }
    return LearnedState(**{**values, **changes})


def event(name: str, kind: str, hours: int, actor: str = "vinh", note: str = "") -> StateEvent:
    return StateEvent.model_validate(
        {
            "state_id": name,
            "kind": kind,
            "actor": actor,
            "at": START + timedelta(hours=hours),
            "note": note,
        }
    )
