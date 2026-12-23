"""Snapshot scorecard: duy nhất theo (ngày dữ liệu, model spec); cùng dấu vân tay thì không ghi."""

import sqlite3
from datetime import UTC, date, datetime, timedelta
from typing import Any

import pytest

from stock_analysis.adapters.storage.sqlite.repository import SqliteRepository
from stock_analysis.core.models import ScorecardSnapshot

DAY = date(2024, 7, 12)
NOW = datetime(2024, 7, 12, 22, 0, tzinfo=UTC)


def snapshot(
    *,
    day: date = DAY,
    spec: str = "spec00000001",
    digest: str = "digest-1",
    payload: dict[str, Any] | None = None,
    at: datetime = NOW,
) -> ScorecardSnapshot:
    return ScorecardSnapshot(
        data_day=day,
        model_spec_version=spec,
        backtest_run_id=None,
        outcomes_digest=digest,
        payload=payload or {"cells": [{"scope": "all"}]},
        run_id="00000000-0000-4000-8000-000000000003",
        code_version="abc123",
        created_at=at,
    )


def test_a_saved_snapshot_is_read_back_with_its_payload_and_an_id(
    repository: SqliteRepository,
) -> None:
    assert repository.save_snapshot(snapshot()) == "inserted"

    loaded = repository.latest_snapshot()

    assert loaded is not None
    assert loaded.snapshot_id is not None
    assert loaded.model_copy(update={"snapshot_id": None}) == snapshot()


def test_nothing_is_returned_when_there_is_no_snapshot(repository: SqliteRepository) -> None:
    assert repository.latest_snapshot() is None
    assert repository.latest_snapshot("spec00000001") is None
    assert repository.list_snapshots() == []


def test_the_same_digest_writes_nothing(repository: SqliteRepository) -> None:
    repository.save_snapshot(snapshot())
    [first] = repository.list_snapshots()

    result = repository.save_snapshot(snapshot(at=NOW + timedelta(hours=1)))

    assert result == "unchanged"
    [after] = repository.list_snapshots()
    assert after == first


def test_another_digest_replaces_the_row_of_that_day(repository: SqliteRepository) -> None:
    repository.save_snapshot(snapshot(payload={"cells": [{"scope": "old"}]}))

    result = repository.save_snapshot(
        snapshot(digest="digest-2", payload={"cells": [{"scope": "new"}]})
    )

    assert result == "replaced"
    [only] = repository.list_snapshots()
    assert only.payload == {"cells": [{"scope": "new"}]}
    assert only.outcomes_digest == "digest-2"


def test_two_model_specs_on_the_same_day_are_two_rows(repository: SqliteRepository) -> None:
    repository.save_snapshot(snapshot(spec="spec-a"))
    repository.save_snapshot(snapshot(spec="spec-b"))

    assert {item.model_spec_version for item in repository.list_snapshots()} == {"spec-a", "spec-b"}
    assert [
        i.model_spec_version for i in repository.list_snapshots(model_spec_version="spec-b")
    ] == ["spec-b"]


def test_each_day_is_its_own_row_and_latest_is_the_newest_day(repository: SqliteRepository) -> None:
    repository.save_snapshot(snapshot(day=DAY, digest="d1"))
    repository.save_snapshot(snapshot(day=DAY + timedelta(days=3), digest="d2"))
    repository.save_snapshot(snapshot(day=DAY - timedelta(days=3), digest="d3"))

    days = [item.data_day for item in repository.list_snapshots()]
    latest = repository.latest_snapshot()

    assert days == sorted(days)
    assert len(days) == 3
    assert latest is not None
    assert latest.data_day == DAY + timedelta(days=3)


def test_latest_can_be_limited_to_a_model_spec(repository: SqliteRepository) -> None:
    repository.save_snapshot(snapshot(spec="spec-a", day=DAY))
    repository.save_snapshot(snapshot(spec="spec-b", day=DAY + timedelta(days=1)))

    latest = repository.latest_snapshot("spec-a")

    assert latest is not None
    assert latest.model_spec_version == "spec-a"


def test_the_database_itself_rejects_a_second_row_for_the_same_day_and_spec(
    repository: SqliteRepository,
) -> None:
    repository.save_snapshot(snapshot())

    with pytest.raises(sqlite3.IntegrityError):
        repository.connection.execute(
            "INSERT INTO scorecard_snapshots "
            "(data_day, model_spec_version, outcomes_digest, payload, run_id, code_version, "
            "created_at) VALUES ('2024-07-12', 'spec00000001', 'x', '{}', 'r', 'c', 't')"
        )
