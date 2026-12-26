"""Chọn champion theo phiên và suy ra challenger đang mở; đều là hàm thuần."""

from datetime import UTC, date, datetime, timedelta
from typing import Any

import pytest
from pydantic import ValidationError

from stock_analysis.core.challenger import (
    Challenger,
    ChallengerEvent,
    ConditionResult,
    Promotion,
    open_challengers,
    promotion_at,
)

NOW = datetime(2026, 12, 1, 10, tzinfo=UTC)


def promotion(new: str, effective: date, **changes: Any) -> Promotion:
    values: dict[str, Any] = {
        "old_spec": "base",
        "new_spec": new,
        "experiment_id": "e1",
        "overlay": {"aggregator": {"min_signals": 1}},
        "conditions": (ConditionResult(name="a", passed=True, detail="đạt"),),
        "approver": "me",
        "note": "lý do",
        "at": NOW,
        "effective_from": effective,
        **changes,
    }
    return Promotion.model_validate(values)


def challenger(spec: str, experiment: str = "e1") -> Challenger:
    return Challenger(model_spec_version=spec, experiment_id=experiment, overlay={}, created_at=NOW)


def event(spec: str, kind: str, minutes: int, experiment: str = "e1") -> ChallengerEvent:
    return ChallengerEvent.model_validate(
        {
            "model_spec_version": spec,
            "experiment_id": experiment,
            "kind": kind,
            "actor": "me",
            "at": NOW + timedelta(minutes=minutes),
        }
    )


def test_without_a_promotion_the_base_configuration_is_the_champion() -> None:
    assert promotion_at([], date(2026, 12, 1)) is None


def test_a_promotion_counts_from_its_effective_session() -> None:
    found = [promotion("new", date(2026, 12, 3))]

    assert promotion_at(found, date(2026, 12, 2)) is None
    assert promotion_at(found, date(2026, 12, 3)) == found[0]
    assert promotion_at(found, date(2027, 1, 4)) == found[0]


def test_the_latest_effective_promotion_wins() -> None:
    first = promotion("a", date(2026, 12, 3))
    second = promotion("b", date(2026, 12, 10), old_spec="a")

    assert promotion_at([first, second], date(2026, 12, 9)) == first
    assert promotion_at([first, second], date(2026, 12, 10)) == second


def test_two_promotions_for_the_same_session_use_the_one_written_last() -> None:
    first = promotion("a", date(2026, 12, 3))
    second = promotion("b", date(2026, 12, 3), old_spec="a")

    assert promotion_at([first, second], date(2026, 12, 3)) == second


def test_open_challengers_follow_the_event_log() -> None:
    known = [challenger("a"), challenger("b"), challenger("c")]
    events = [
        event("a", "opened", 0),
        event("b", "opened", 1),
        event("c", "opened", 2),
        event("a", "closed", 3),
        event("c", "promoted", 4),
    ]

    assert [item.model_spec_version for item in open_challengers(known, events)] == ["b"]


def test_a_closed_challenger_can_be_opened_again() -> None:
    events = [event("a", "opened", 0), event("a", "closed", 1), event("a", "opened", 2)]

    assert open_challengers([challenger("a")], events) == [challenger("a")]


def test_the_same_model_in_two_experiments_is_two_challengers() -> None:
    known = [challenger("a", "e1"), challenger("a", "e2")]
    events = [
        event("a", "opened", 0, "e1"),
        event("a", "closed", 1, "e1"),
        event("a", "opened", 2, "e2"),
    ]

    assert open_challengers(known, events) == [known[1]]


def test_a_promotion_needs_an_approver_and_a_note() -> None:
    for changes in ({"approver": ""}, {"note": ""}):
        with pytest.raises(ValidationError):
            promotion("new", date(2026, 12, 3), **changes)
