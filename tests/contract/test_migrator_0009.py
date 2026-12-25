"""Migration `0009`: dựng lại `pipeline_runs`, `alerts`, `daily_bars_history` giữ nguyên dòng,
nhận giá trị mới, và thêm bảng `reconciliation_results` chỉ-thêm (US4)."""

import shutil
import sqlite3
from collections.abc import Iterator
from pathlib import Path

import pytest

from stock_analysis.adapters.storage.sqlite import migrator
from stock_analysis.adapters.storage.sqlite.connection import connect

STAMP = "2026-12-01T00:00:00+00:00"


@pytest.fixture
def old_directory(tmp_path: Path) -> Path:
    """Thư mục chỉ có các migration từ `0001` đến `0008`."""
    target = tmp_path / "migrations_v8"
    target.mkdir()
    for path in migrator.MIGRATIONS_DIR.glob("*.sql"):
        if int(path.name[:4]) <= 8:
            shutil.copy(path, target / path.name)
    return target


@pytest.fixture
def connection(tmp_path: Path) -> Iterator[sqlite3.Connection]:
    database = connect(tmp_path / "db" / "test.db")
    yield database
    database.close()


def seed_version_8(connection: sqlite3.Connection, directory: Path) -> None:
    assert migrator.migrate(connection, directory) == 8
    connection.executescript(
        f"""
        INSERT INTO pipeline_runs (run_id, step, symbol, "trigger", status, started_at, message)
        VALUES ('r1', 'ingest', '*', 'manual', 'ok', '{STAMP}', 'đã nạp'),
               ('r1', 'analyze', 'VCB', 'manual', 'failed', '{STAMP}', 'lỗi');
        INSERT INTO alerts (kind, subject, message, first_seen_at, last_seen_at, occurrences,
                            status)
        VALUES ('data_stale', 'data', 'dữ liệu cũ', '{STAMP}', '{STAMP}', 2, 'open');
        INSERT INTO raw_files (file_id, source, dataset, file_date, sha256, path, size_bytes,
                               fetched_at, origin)
        VALUES ('f1', 'csv_cafef', 'raw', '2026-12-01', '{"a" * 64}', 'x', 1, '{STAMP}',
                'download'),
               ('f2', 'csv_cafef', 'raw', '2026-12-02', '{"b" * 64}', 'y', 1, '{STAMP}',
                'download');
        INSERT INTO daily_bars_history (symbol, date, open, high, low, close, volume, derived,
            file_id, ingested_at, replaced_at, replaced_by_file_id, reason)
        VALUES ('VCB', '2026-12-01', 1, 2, 1, 2, 100, 0, 'f1', '{STAMP}', '{STAMP}', 'f2',
                'source_revision');
        """
    )
    connection.commit()


def rows(connection: sqlite3.Connection, table: str) -> list[tuple[object, ...]]:
    return [tuple(row) for row in connection.execute(f"SELECT * FROM {table} ORDER BY 1, 2")]


def test_upgrading_from_version_8_keeps_every_row(
    connection: sqlite3.Connection, old_directory: Path
) -> None:
    seed_version_8(connection, old_directory)
    before = {
        name: rows(connection, name) for name in ("pipeline_runs", "alerts", "daily_bars_history")
    }

    assert migrator.migrate(connection) == migrator.latest_version() == 11

    for name, expected in before.items():
        assert rows(connection, name) == expected
    assert len(before["pipeline_runs"]) == 2


def insert_run(connection: sqlite3.Connection, status: str) -> None:
    connection.execute(
        'INSERT INTO pipeline_runs (run_id, step, symbol, "trigger", status, started_at) '
        "VALUES (?, 'analyze', ?, 'manual', ?, ?)",
        (f"run-{status}", "VCB", status, STAMP),
    )


def insert_alert(connection: sqlite3.Connection, kind: str, subject: str = "VCB") -> None:
    connection.execute(
        "INSERT INTO alerts (kind, subject, message, first_seen_at, last_seen_at, occurrences, "
        "status) VALUES (?, ?, 'm', ?, ?, 1, 'open')",
        (kind, subject, STAMP, STAMP),
    )


@pytest.fixture
def upgraded(connection: sqlite3.Connection) -> sqlite3.Connection:
    migrator.migrate(connection)
    return connection


def test_a_blocked_run_is_accepted_and_an_unknown_status_is_not(
    upgraded: sqlite3.Connection,
) -> None:
    insert_run(upgraded, "blocked")

    with pytest.raises(sqlite3.IntegrityError):
        insert_run(upgraded, "exploded")


@pytest.mark.parametrize("kind", ["quality_blocked", "source_fallback", "reconcile_failed"])
def test_the_three_new_alert_kinds_are_accepted(upgraded: sqlite3.Connection, kind: str) -> None:
    insert_alert(upgraded, kind)

    with pytest.raises(sqlite3.IntegrityError):
        insert_alert(upgraded, "made_up_kind")


def test_only_one_open_alert_per_kind_and_subject(upgraded: sqlite3.Connection) -> None:
    insert_alert(upgraded, "quality_blocked", "VCB")
    insert_alert(upgraded, "quality_blocked", "SSI")

    with pytest.raises(sqlite3.IntegrityError):
        insert_alert(upgraded, "quality_blocked", "VCB")


def test_the_history_accepts_source_switch_and_rejects_unknown_reasons(
    upgraded: sqlite3.Connection,
) -> None:
    upgraded.executescript(
        f"""
        INSERT INTO raw_files (file_id, source, dataset, file_date, sha256, path, size_bytes,
                               fetched_at, origin)
        VALUES ('f1', 'a', 'raw', '2026-12-01', '{"a" * 64}', 'x', 1, '{STAMP}', 'download');
        """
    )
    sql = (
        "INSERT INTO daily_bars_history (symbol, date, open, high, low, close, volume, derived, "
        "file_id, ingested_at, replaced_at, replaced_by_file_id, reason) "
        f"VALUES ('VCB', '2026-12-01', 1, 2, 1, 2, 100, 0, 'f1', '{STAMP}', '{STAMP}', 'f1', ?)"
    )

    upgraded.execute(sql, ("source_switch",))

    with pytest.raises(sqlite3.IntegrityError):
        upgraded.execute(sql, ("whatever",))


def test_the_history_index_is_recreated(upgraded: sqlite3.Connection) -> None:
    names = {
        row[0] for row in upgraded.execute("SELECT name FROM sqlite_master WHERE type='index'")
    }

    assert {"daily_bars_history_by_symbol", "alerts_one_open", "pipeline_runs_by_step"} <= names


# --- reconciliation_results (T087) -----------------------------------------------------------

RESULT_SQL = (
    "INSERT INTO reconciliation_results (run_id, symbol, source_a, source_b, date_from, date_to, "
    "sessions, compared, only_a, only_b, close_mismatch, volume_mismatch, missing_rate, "
    "mismatch_rate, verdict, worst, thresholds, created_at) "
    f"VALUES ('r1', 'VCB', 'a', 'b', '2026-11-01', '2026-12-01', 20, 18, 1, 1, 0, 0, 0.1, 0.0, "
    f"?, '[]', '{{}}', '{STAMP}')"
)


def test_reconciliation_results_cannot_be_written_twice(upgraded: sqlite3.Connection) -> None:
    upgraded.execute(RESULT_SQL, ("PASS",))

    with pytest.raises(sqlite3.IntegrityError):
        upgraded.execute(RESULT_SQL, ("FAIL",))
    with pytest.raises(sqlite3.IntegrityError):
        upgraded.execute(RESULT_SQL, ("MAYBE",))


def test_reconciliation_results_cannot_be_updated_or_deleted(upgraded: sqlite3.Connection) -> None:
    upgraded.execute(RESULT_SQL, ("PASS",))

    with pytest.raises(sqlite3.DatabaseError, match="không được sửa"):
        upgraded.execute("UPDATE reconciliation_results SET verdict = 'FAIL'")
    with pytest.raises(sqlite3.DatabaseError, match="không được xóa"):
        upgraded.execute("DELETE FROM reconciliation_results")
