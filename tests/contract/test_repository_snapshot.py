"""Contract test: bản chụp cơ sở dữ liệu để sao lưu (`snapshot(to)`)."""

import sqlite3
import uuid
from datetime import datetime
from pathlib import Path

from stock_analysis.adapters.storage.sqlite.repository import SqliteRepository
from stock_analysis.core.models import RunRecord
from tests.helpers.clock import VIETNAM

STARTED = datetime(2024, 6, 28, 21, 45, tzinfo=VIETNAM)


def save(repository: SqliteRepository, step: str) -> None:
    repository.save_run(
        RunRecord(
            run_id=str(uuid.uuid4()),
            step=step,
            trigger="manual",
            status="ok",
            started_at=STARTED,
        )
    )


def steps_in(path: Path) -> list[str]:
    database = sqlite3.connect(path)
    try:
        return sorted(row[0] for row in database.execute("SELECT step FROM pipeline_runs"))
    finally:
        database.close()


def test_the_snapshot_is_a_readable_database_with_every_committed_row(
    repository: SqliteRepository, tmp_path: Path
) -> None:
    save(repository, "ingest")
    save(repository, "quality")
    target = tmp_path / "out" / "snapshot.sqlite"

    repository.snapshot(target)

    assert steps_in(target) == ["ingest", "quality"]
    database = sqlite3.connect(target)
    try:
        assert database.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    finally:
        database.close()


def test_the_snapshot_has_every_row_even_while_another_connection_is_writing(
    repository: SqliteRepository, tmp_path: Path
) -> None:
    save(repository, "ingest")
    other = sqlite3.connect(repository.path, isolation_level=None, timeout=30)
    try:
        other.execute("BEGIN IMMEDIATE")
        other.execute(
            "INSERT INTO pipeline_runs (run_id, step, symbol, trigger, status, started_at) "
            "VALUES (?, 'uncommitted', '*', 'manual', 'ok', ?)",
            (str(uuid.uuid4()), STARTED.isoformat()),
        )
        target = tmp_path / "snapshot.sqlite"

        repository.snapshot(target)

        # Chỉ có dữ liệu đã commit: dòng đang ghi dở của kết nối kia không lọt vào.
        assert steps_in(target) == ["ingest"]
    finally:
        other.execute("ROLLBACK")
        other.close()


def test_the_snapshot_is_not_a_byte_copy_of_the_open_file_and_leaves_it_alone(
    repository: SqliteRepository, tmp_path: Path
) -> None:
    save(repository, "ingest")
    before = repository.path.read_bytes()
    target = tmp_path / "snapshot.sqlite"

    repository.snapshot(target)

    assert target != repository.path
    assert repository.path.read_bytes() == before
    # Bản chụp đứng một mình: không kèm file `-wal` hay `-shm`.
    assert not (tmp_path / "snapshot.sqlite-wal").exists()
    assert sorted(path.name for path in tmp_path.glob("snapshot*")) == ["snapshot.sqlite"]


def test_the_repository_keeps_working_after_a_snapshot(
    repository: SqliteRepository, tmp_path: Path
) -> None:
    save(repository, "ingest")
    repository.snapshot(tmp_path / "snapshot.sqlite")

    save(repository, "quality")

    assert [run.step for run in repository.list_runs()] == ["ingest", "quality"]
    assert steps_in(tmp_path / "snapshot.sqlite") == ["ingest"]


def test_a_snapshot_over_an_existing_file_replaces_it(
    repository: SqliteRepository, tmp_path: Path
) -> None:
    target = tmp_path / "snapshot.sqlite"
    save(repository, "ingest")
    repository.snapshot(target)
    save(repository, "quality")

    repository.snapshot(target)

    assert steps_in(target) == ["ingest", "quality"]
