"""Kho mở chỉ đọc cho dashboard (FR-015): đọc được, mọi lệnh ghi bị cơ sở dữ liệu từ chối, không
chạy migration, và cơ sở dữ liệu thiếu hoặc sai phiên bản thì báo lỗi rõ."""

import sqlite3
from datetime import UTC, date, datetime
from pathlib import Path

import pytest

from stock_analysis.adapters.storage.sqlite.repository import RequestRepository, SqliteRepository
from stock_analysis.core.errors import ConfigError
from stock_analysis.core.models import ScorecardSnapshot

NOW = datetime(2024, 7, 12, 22, 0, tzinfo=UTC)


@pytest.fixture
def database(tmp_path: Path) -> Path:
    """File cơ sở dữ liệu đã tạo bảng, có một cảnh báo."""
    path = tmp_path / "read_only.db"
    writer = SqliteRepository(path)
    try:
        writer.migrate()
        writer.raise_alert("data_stale", "data", "Dữ liệu cũ", at=NOW)
    finally:
        writer.close()
    return path


@pytest.fixture
def reader(database: Path) -> SqliteRepository:
    return SqliteRepository(database, read_only=True)


def snapshot() -> ScorecardSnapshot:
    return ScorecardSnapshot(
        data_day=date(2024, 7, 12),
        model_spec_version="spec00000001",
        backtest_run_id=None,
        outcomes_digest="digest-1",
        payload={"cells": []},
        run_id="00000000-0000-4000-8000-000000000003",
        code_version="abc123",
        created_at=NOW,
    )


def test_a_read_only_repository_reads_what_the_writer_saved(reader: SqliteRepository) -> None:
    try:
        [alert] = reader.list_alerts()
        assert (alert.kind, alert.subject) == ("data_stale", "data")
        assert reader.list_snapshots() == []
        assert reader.schema_version() == reader.latest_schema_version()
    finally:
        reader.close()


def test_every_write_is_refused_by_the_database(reader: SqliteRepository) -> None:
    try:
        with pytest.raises(sqlite3.OperationalError, match="readonly"):
            reader.raise_alert("disk_high", "disk", "Đĩa đầy", at=NOW)
        with pytest.raises(sqlite3.OperationalError, match="readonly"):
            reader.save_snapshot(snapshot())
        with pytest.raises(sqlite3.OperationalError, match="readonly"):
            reader.save_forecasts("00000000-0000-4000-8000-000000000001", [], [])
    finally:
        reader.close()


def test_a_read_only_repository_does_not_migrate(reader: SqliteRepository) -> None:
    try:
        with pytest.raises(ConfigError, match="chỉ đọc"):
            reader.migrate()
    finally:
        reader.close()


def test_the_writer_still_sees_nothing_changed_after_the_refused_writes(
    database: Path, reader: SqliteRepository
) -> None:
    try:
        with pytest.raises(sqlite3.OperationalError):
            reader.save_snapshot(snapshot())
    finally:
        reader.close()
    writer = SqliteRepository(database)
    try:
        assert writer.list_snapshots() == []
        assert len(writer.list_alerts()) == 1
    finally:
        writer.close()


def test_a_missing_database_is_reported_and_not_created(tmp_path: Path) -> None:
    path = tmp_path / "missing" / "none.db"

    with pytest.raises(ConfigError, match="chưa có"):
        SqliteRepository(path, read_only=True).list_alerts()

    assert not path.exists()
    assert not path.parent.exists()


def test_a_database_of_another_schema_version_is_reported(tmp_path: Path) -> None:
    path = tmp_path / "old.db"
    connection = sqlite3.connect(path)
    connection.execute("PRAGMA user_version = 3")
    connection.execute("CREATE TABLE pipeline_runs (x)")
    connection.commit()
    connection.close()
    repository = SqliteRepository(path, read_only=True)

    try:
        with pytest.raises(ConfigError, match=r"phiên bản 3"):
            repository.list_alerts()
    finally:
        repository.close()


def test_a_request_repository_is_read_only_and_reads_each_price_series_once(
    database: Path,
) -> None:
    repository = RequestRepository(database)
    seen: list[str] = []
    try:
        repository.connection.set_trace_callback(seen.append)
        first = repository.load_bars("MBB")
        first["note"] = "người gọi sửa bản của mình"
        second = repository.load_bars("MBB")

        assert sum("daily_bars" in statement for statement in seen) == 1
        assert "note" not in second.columns
        with pytest.raises(sqlite3.OperationalError):
            repository.raise_alert("data_stale", "data", "x", at=NOW)
    finally:
        repository.close()
