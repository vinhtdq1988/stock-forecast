"""`Signal`: miền giá trị, lý do bắt buộc khi có hướng, tín hiệu rỗng."""

from datetime import date
from typing import Any

import pytest
from pydantic import ValidationError

from stock_analysis.core.models import Reason, Signal

REASON = Reason(code="MA_UP", text="SMA 20 nằm trên SMA 50", values={"fast": 20})


def signal(**changes: Any) -> Signal:
    values: dict[str, Any] = {
        "symbol": "MBB",
        "as_of_date": date(2024, 6, 28),
        "analyzer_id": "trend",
        "analyzer_version": "1",
        "horizon": "h5",
        "direction": 1,
        "strength": 0.6,
        "confidence": 0.8,
        "rationale": [REASON],
    }
    return Signal.model_validate({**values, **changes})


def test_a_valid_signal() -> None:
    built = signal(probs={"up": 0.5, "side": 0.3, "down": 0.2}, metadata={"adx": 30.0})

    assert built.rationale == (REASON,)
    assert not built.is_empty


@pytest.mark.parametrize(
    "changes",
    [
        {"direction": 2},
        {"direction": 0.5},
        {"strength": -0.1},
        {"strength": 1.1},
        {"confidence": 1.1},
        {"strength": float("nan")},
        {"probs": {"up": -0.1, "side": 0.6, "down": 0.5}},
        {"probs": {"up": 0.5, "side": 0.3, "down": 0.3}},
        {"horizon": ""},
    ],
)
def test_values_outside_the_range_are_rejected(changes: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        signal(**changes)


@pytest.mark.parametrize("direction", [1, -1])
def test_a_direction_needs_a_reason(direction: int) -> None:
    with pytest.raises(ValidationError, match="lý do"):
        signal(direction=direction, rationale=[])


def test_no_direction_needs_no_reason() -> None:
    assert signal(direction=0, rationale=[]).direction == 0


@pytest.mark.parametrize(
    "changes",
    [{"strength": 0.0}, {"confidence": 0.0}],
)
def test_a_signal_without_strength_or_confidence_is_empty(changes: dict[str, Any]) -> None:
    assert signal(**changes).is_empty
