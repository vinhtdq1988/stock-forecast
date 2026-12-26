"""Áp bộ hiệu chỉnh và chọn trạng thái học hiện hành (FR-032, FR-034, FR-035)."""

import math
from datetime import date, timedelta
from typing import Any

import pytest

from stock_analysis.backtest.refit import _state_id
from stock_analysis.core.learned import (
    Calibration,
    LearnedParams,
    active_state,
    apply_calibration,
    previous_state,
    state_statuses,
)
from tests.helpers.learned import START, event, state
from tests.helpers.ml_world import model

DAY = date(2024, 6, 28)


def at(hours: int) -> dict[str, Any]:
    return {"at": START + timedelta(hours=hours), "as_of": DAY, "model_spec_version": "spec"}


def test_a_neutral_calibration_changes_nothing() -> None:
    points = (0.123, 0.456, 0.421)

    assert apply_calibration(points, Calibration(temperature=1.0)) == points


def test_a_hand_computed_calibration() -> None:
    # Nhiệt độ 2 lấy căn bậc hai; độ lệch ln 2 nhân đôi lớp tăng.
    # (0,64; 0,16; 0,20) → (2·0,8; 0,4; √0,2) = (1,6; 0,4; 0,4472), tổng 2,4472.
    found = apply_calibration((0.64, 0.16, 0.20), Calibration(temperature=2.0, bias_up=math.log(2)))

    assert found == pytest.approx((1.6 / 2.447214, 0.4 / 2.447214, 0.447214 / 2.447214), abs=1e-6)


@pytest.mark.parametrize("points", [(1.0, 0.0, 0.0), (0.0, 0.5, 0.5), (1 / 3, 1 / 3, 1 / 3)])
@pytest.mark.parametrize("temperature", [0.05, 0.5, 20.0])
def test_the_result_is_always_a_probability_vector(
    points: tuple[float, float, float], temperature: float
) -> None:
    found = apply_calibration(
        points, Calibration(temperature=temperature, bias_up=3.0, bias_down=-3.0)
    )

    assert all(math.isfinite(value) and 0 <= value <= 1 for value in found)
    assert sum(found) == pytest.approx(1.0, abs=1e-12)


STATES = [state("a"), state("b"), state("c")]


def test_a_pending_state_is_not_used_until_it_is_approved() -> None:
    events = [event("a", "created", 0), event("a", "approved", 5)]

    assert active_state(STATES, events, **at(4)) is None
    assert active_state(STATES, events, **at(5)) == STATES[0]


def test_restoring_brings_back_the_older_state_and_history_is_kept() -> None:
    events = [
        event("a", "created", 0),
        event("a", "approved", 1),
        event("b", "created", 2),
        event("b", "approved", 3),
        event("a", "superseded", 3),
        event("a", "restored", 6),
        event("b", "superseded", 6),
    ]

    assert active_state(STATES, events, **at(2)) == STATES[0]
    assert active_state(STATES, events, **at(4)) == STATES[1]
    assert active_state(STATES, events, **at(7)) == STATES[0]
    assert previous_state(STATES, events, **at(4)) == STATES[0]
    assert previous_state(STATES, events, **at(7)) == STATES[1]
    assert previous_state(STATES, events, **at(2)) is None
    assert state_statuses(events) == {"a": "active", "b": "superseded"}


def test_a_state_learned_after_the_day_or_for_another_model_is_ignored() -> None:
    later = state("late", cutoff=DAY + timedelta(days=1))
    other = state("other", model_spec_version="other")
    events = [
        event("a", "approved", 1),
        event("late", "approved", 2),
        event("other", "approved", 3),
    ]

    assert active_state([*STATES, later, other], events, **at(9)) == STATES[0]
    same_day = state("late", cutoff=DAY)
    assert active_state([*STATES, same_day, other], events, **at(9)) == same_day


def test_every_status_of_the_life_cycle() -> None:
    events = [
        event("a", "created", 0),
        event("b", "created", 1),
        event("b", "rejected", 1),
        event("c", "created", 2),
        event("a", "superseded", 2),
    ]

    assert state_statuses(events) == {"a": "superseded", "b": "rejected", "c": "pending"}


def state_id_with(**changes: Any) -> str:
    """Mã của một trạng thái mẫu; `changes` là các trường học máy của khung h5."""
    items = state("a").params
    return _state_id(
        model_spec_version="spec",
        parent_id=None,
        cutoff=date(2024, 5, 31),
        params={**items, "h5": items["h5"].model_copy(update=changes)},
        guards=(),
        data_fingerprint="data",
    )


def test_the_id_of_a_state_without_machine_learning_is_pinned() -> None:
    """Mã của các trạng thái đã lưu không được đổi khi thêm trường mới."""
    assert state_id_with() == "a68866afff9bb56d"


@pytest.mark.parametrize("name", ["ml_trend", "meta_model", "regime_weights"])
def test_an_empty_field_is_left_out_of_the_id(name: str) -> None:
    assert name in LearnedParams.model_fields
    assert state_id_with(**{name: None}) == state_id_with()


def test_a_learned_model_changes_the_id() -> None:
    first, second = model(), model(intercepts=(0.2, 0.0, -0.2))

    found = {state_id_with(ml_trend=item) for item in (None, first, second)}

    assert len(found) == 3
