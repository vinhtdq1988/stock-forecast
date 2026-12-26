"""`Forecast`: miền giá trị và các giá trị cố định của Phase 1."""

from datetime import date
from typing import Any

import pytest
from pydantic import ValidationError

from stock_analysis.core.models import Forecast


def forecast(**changes: Any) -> Forecast:
    values: dict[str, Any] = {
        "symbol": "MBB",
        "as_of_date": date(2024, 6, 28),
        "horizon": "h5",
        "p_up": 0.5,
        "p_side": 0.3,
        "p_down": 0.2,
        "label": "UP",
        "uncertain": False,
        "confidence": 0.5,
        "agreement": 1.0,
        "aggregator_id": "weighted_vote",
        "label_rule": {"method": "atr", "horizon_sessions": 5, "thr": 0.02},
        "ref_close": 22_000.0,
        "data_cutoff": date(2024, 6, 28),
    }
    return Forecast.model_validate({**values, **changes})


@pytest.mark.parametrize(
    "changes",
    [
        {"calibrated": True, "learned_state_version": "state"},
        {"learned_state_version": "state"},
        {"safe_mode": True, "uncertain": True},
        {"role": "challenger", "experiment_id": "e1"},
    ],
)
def test_the_learning_fields_accept_real_values(changes: dict[str, Any]) -> None:
    built = forecast(**changes)

    assert {name: getattr(built, name) for name in changes} == changes


def test_phase_1_values() -> None:
    built = forecast()

    assert (built.role, built.calibrated, built.safe_mode) == ("champion", False, False)
    assert built.learned_state_version is None
    assert built.experiment_id is None
    assert built.live_eligible is False
    assert built.key_levels.supports == ()


@pytest.mark.parametrize(
    "changes",
    [
        {"p_up": -0.1, "p_side": 0.9},
        {"p_up": 0.6},
        {"confidence": 1.5},
        {"agreement": -0.1},
        {"label": "FLAT"},
        {"role": "other"},
        {"role": "challenger"},  # challenger mà không gắn thí nghiệm
        {"role": "challenger", "experiment_id": ""},
        {"experiment_id": "e1"},  # champion thì không gắn thí nghiệm
        {"calibrated": True},  # hiệu chỉnh mà không nói dùng trạng thái học nào
        {"safe_mode": True, "uncertain": False},
        {"learned_state_version": ""},
        {"ref_close": 0.0},
    ],
)
def test_values_outside_the_range_are_rejected(changes: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        forecast(**changes)
