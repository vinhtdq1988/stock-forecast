"""Kho challenger và promotion: chỉ thêm, giữ thứ tự, promotion ghi trọn hoặc không ghi gì."""

import sqlite3
from datetime import UTC, date, datetime

import pytest

from stock_analysis.adapters.storage.sqlite.repository import SqliteRepository
from stock_analysis.core.challenger import (
    Challenger,
    ChallengerEvent,
    ConditionResult,
    Promotion,
)
from stock_analysis.core.models import Experiment

NOW = datetime(2026, 12, 1, 10, tzinfo=UTC)
OVERLAY = {"aggregator": {"min_signals": 1}, "analyzers": [{"id": "trend", "enabled": True}]}
CHALLENGER = Challenger(
    model_spec_version="new", experiment_id="e1", overlay=OVERLAY, created_at=NOW
)
OPENED = ChallengerEvent(
    model_spec_version="new", experiment_id="e1", kind="opened", actor="me", at=NOW, note="thử"
)
PROMOTION = Promotion(
    old_spec="base",
    new_spec="new",
    experiment_id="e1",
    overlay=OVERLAY,
    conditions=(
        ConditionResult(name="backtest", passed=True, detail="p = 0,001", values={"p": 0.001}),
        ConditionResult(name="shadow", passed=True, detail="60 phiên"),
    ),
    approver="me",
    note="đủ bằng chứng",
    at=NOW,
    effective_from=date(2026, 12, 2),
)


def experiment(repository: SqliteRepository) -> Experiment:
    created = Experiment(
        experiment_id="e1", registered_at=NOW, hypothesis="h", success_criteria="c"
    )
    repository.create_experiment(created)
    return created


def closed(item: Experiment) -> Experiment:
    return item.model_copy(update={"status": "closed", "decision": "accepted", "result": "ok"})


def test_a_challenger_and_its_events_are_read_back(repository: SqliteRepository) -> None:
    experiment(repository)

    repository.save_challenger(CHALLENGER, OPENED)
    repository.save_challenger_event(OPENED.model_copy(update={"kind": "closed", "note": ""}))

    assert repository.load_challengers() == [CHALLENGER]
    events = repository.load_challenger_events()
    assert [item.kind for item in events] == ["opened", "closed"]
    assert events[0].model_copy(update={"event_id": None}) == OPENED
    assert [item.event_id for item in events] == sorted(item.event_id or 0 for item in events)


def test_opening_again_only_adds_an_event(repository: SqliteRepository) -> None:
    experiment(repository)
    repository.save_challenger(CHALLENGER, OPENED)

    repository.save_challenger(CHALLENGER, OPENED)

    assert repository.load_challengers() == [CHALLENGER]
    assert len(repository.load_challenger_events()) == 2


def test_a_challenger_needs_a_known_experiment(repository: SqliteRepository) -> None:
    repository.migrate()

    with pytest.raises(sqlite3.IntegrityError):
        repository.save_challenger(CHALLENGER, OPENED)

    assert repository.load_challengers() == []


def test_a_promotion_is_saved_with_its_experiment(repository: SqliteRepository) -> None:
    item = experiment(repository)
    repository.save_challenger(CHALLENGER, OPENED)
    promoted = OPENED.model_copy(update={"kind": "promoted"})

    repository.save_promotion(PROMOTION, closed(item), promoted)

    [found] = repository.load_promotions()
    assert found.promotion_id is not None
    assert found.model_copy(update={"promotion_id": None}) == PROMOTION
    saved = repository.get_experiment("e1")
    assert saved is not None
    assert (saved.status, saved.decision, saved.result) == ("closed", "accepted", "ok")
    assert [event.kind for event in repository.load_challenger_events()] == ["opened", "promoted"]


def test_a_failed_promotion_writes_nothing(repository: SqliteRepository) -> None:
    item = experiment(repository)
    repository.save_challenger(CHALLENGER, OPENED)
    unknown = OPENED.model_copy(update={"kind": "promoted", "model_spec_version": "missing"})

    with pytest.raises(sqlite3.IntegrityError):
        repository.save_promotion(PROMOTION, closed(item), unknown)

    assert repository.load_promotions() == []
    assert repository.get_experiment("e1") == item
    assert len(repository.load_challenger_events()) == 1
