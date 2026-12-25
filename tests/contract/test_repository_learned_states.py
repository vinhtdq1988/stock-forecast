"""Kho trạng thái học: bất biến, sự kiện chỉ ghi thêm (US6)."""

import sqlite3
from pathlib import Path

import pytest

from stock_analysis.adapters.storage.sqlite.repository import SqliteRepository
from stock_analysis.core.learned import GuardResult, state_statuses
from tests.helpers.learned import event, state


@pytest.fixture
def repository(tmp_path: Path) -> SqliteRepository:
    found = SqliteRepository(tmp_path / "test.db")
    found.migrate()
    return found


def test_a_state_is_read_back_with_every_field(repository: SqliteRepository) -> None:
    saved = state(
        "a",
        guards=(
            GuardResult(
                horizon="h5", name="ece", status="passed", value=0.01, limit=0.02, detail="đạt"
            ),
        ),
    )

    assert repository.save_learned_state(saved, [event("a", "created", 0, "system")])

    assert repository.load_learned_states() == [saved]
    assert repository.load_learned_states(model_spec_version="other") == []
    [created] = repository.load_state_events()
    assert (created.state_id, created.kind, created.actor) == ("a", "created", "system")
    assert created.event_id is not None


def test_the_same_state_is_stored_once(repository: SqliteRepository) -> None:
    assert repository.save_learned_state(state("a"), [event("a", "created", 0)])

    assert not repository.save_learned_state(state("a"), [event("a", "created", 5)])

    assert len(repository.load_learned_states()) == 1
    assert len(repository.load_state_events()) == 1


def test_events_keep_the_order_they_were_written(repository: SqliteRepository) -> None:
    repository.save_learned_state(state("a"), [event("a", "created", 0)])
    repository.save_state_events([event("a", "approved", 1, note="đồng ý")])
    repository.save_state_events([event("a", "superseded", 1), event("a", "restored", 1)])

    events = repository.load_state_events()

    assert [e.kind for e in events] == ["created", "approved", "superseded", "restored"]
    assert events[1].note == "đồng ý"


def test_approving_and_replacing_is_one_transaction(repository: SqliteRepository) -> None:
    repository.save_learned_state(state("a"), [event("a", "created", 0), event("a", "approved", 1)])
    repository.save_learned_state(state("b", parent_id="a"), [event("b", "created", 2)])

    with pytest.raises(sqlite3.IntegrityError):
        repository.save_state_events([event("b", "approved", 3), event("missing", "superseded", 3)])

    assert state_statuses(repository.load_state_events()) == {"a": "active", "b": "pending"}
