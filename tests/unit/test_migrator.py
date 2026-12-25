"""Nâng cấp cấu trúc bảng bằng các file SQL đánh số."""

import sqlite3
from collections.abc import Iterator
from pathlib import Path

import pytest

from stock_analysis.adapters.storage.sqlite import migrator
from stock_analysis.adapters.storage.sqlite.connection import connect, transaction


@pytest.fixture
def connection(tmp_path: Path) -> Iterator[sqlite3.Connection]:
    database = connect(tmp_path / "nested" / "test.db")
    yield database
    database.close()


def tables(connection: sqlite3.Connection) -> set[str]:
    rows = connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
    return {row[0] for row in rows}


def write(directory: Path, name: str, sql: str) -> None:
    directory.mkdir(exist_ok=True)
    (directory / name).write_text(sql, encoding="utf-8")


def test_connection_uses_wal_and_foreign_keys(connection: sqlite3.Connection) -> None:
    assert connection.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
    assert connection.execute("PRAGMA foreign_keys").fetchone()[0] == 1


def test_empty_database_gets_every_table(connection: sqlite3.Connection) -> None:
    assert migrator.current_version(connection) == 0

    version = migrator.migrate(connection)

    assert version == migrator.latest_version() == migrator.current_version(connection)
    assert {"pipeline_runs", "config_versions"} <= tables(connection)


def test_the_schema_has_the_outcome_tables_and_views(connection: sqlite3.Connection) -> None:
    version = migrator.migrate(connection)

    assert version == migrator.latest_version() == 11
    assert {"forecast_outcomes", "signal_outcomes", "baseline_outcomes"} <= tables(connection)
    views = {
        row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type = 'view'")
    }
    assert {"current_outcomes", "scoring_outcomes"} <= views


def test_the_schema_has_append_only_forecast_explanations(connection: sqlite3.Connection) -> None:
    migrator.migrate(connection)

    assert "forecast_explanations" in tables(connection)
    columns = {
        row["name"] for row in connection.execute("PRAGMA table_info(forecast_explanations)")
    }
    assert columns == {
        "forecast_id",
        "lang",
        "text",
        "template_version",
        "backfilled",
        "created_at",
    }
    primary_key = [
        row["name"]
        for row in connection.execute("PRAGMA table_info(forecast_explanations)")
        if row["pk"]
    ]
    assert sorted(primary_key) == ["forecast_id", "lang"]
    triggers = {
        row[0]
        for row in connection.execute(
            "SELECT name FROM sqlite_master WHERE type = 'trigger' "
            "AND tbl_name = 'forecast_explanations'"
        )
    }
    assert triggers == {
        "forecast_explanations_no_update",
        "forecast_explanations_no_delete",
        "forecast_explanations_no_replace",
    }


def test_the_schema_has_scorecard_snapshots_unique_per_day_and_model_spec(
    connection: sqlite3.Connection,
) -> None:
    migrator.migrate(connection)

    assert "scorecard_snapshots" in tables(connection)
    [index] = [
        row
        for row in connection.execute("SELECT name, sql FROM sqlite_master WHERE type = 'index'")
        if row["sql"] and "ON scorecard_snapshots" in row["sql"]
    ]
    assert "UNIQUE" in index["sql"]
    assert "data_day" in index["sql"]
    assert "model_spec_version" in index["sql"]


def test_the_schema_has_the_alerts_table_with_a_conditional_unique_index(
    connection: sqlite3.Connection,
) -> None:
    migrator.migrate(connection)

    assert "alerts" in tables(connection)
    columns = {row["name"] for row in connection.execute("PRAGMA table_info(alerts)")}
    assert columns == {
        "alert_id",
        "kind",
        "subject",
        "message",
        "first_seen_at",
        "last_seen_at",
        "occurrences",
        "status",
        "resolved_at",
        "resolution",
    }
    [index] = [
        row
        for row in connection.execute("SELECT name, sql FROM sqlite_master WHERE type = 'index'")
        if row["sql"] and "ON alerts" in row["sql"]
    ]
    assert "UNIQUE" in index["sql"]
    assert "'open'" in index["sql"]


def test_running_again_changes_nothing(connection: sqlite3.Connection) -> None:
    first = migrator.migrate(connection)
    connection.execute(
        "INSERT INTO config_versions VALUES ('a', 'b', '{}', '2024-01-01T00:00:00+07:00')"
    )

    assert migrator.migrate(connection) == first
    assert connection.execute("SELECT count(*) FROM config_versions").fetchone()[0] == 1


def test_only_newer_files_are_applied_in_number_order(
    connection: sqlite3.Connection, tmp_path: Path
) -> None:
    directory = tmp_path / "migrations"
    write(directory, "0001_a.sql", "CREATE TABLE a (x);")
    assert migrator.migrate(connection, directory) == 1
    write(directory, "0010_c.sql", "INSERT INTO b VALUES (1);")
    write(directory, "0002_b.sql", "CREATE TABLE b (x);")

    assert migrator.migrate(connection, directory) == 10
    assert connection.execute("SELECT x FROM b").fetchall()[0][0] == 1


def test_a_broken_migration_leaves_no_partial_change(
    connection: sqlite3.Connection, tmp_path: Path
) -> None:
    directory = tmp_path / "migrations"
    write(directory, "0001_a.sql", "CREATE TABLE a (x);")
    write(directory, "0002_bad.sql", "CREATE TABLE b (x);\nINSERT INTO nowhere VALUES (1);")

    with pytest.raises(sqlite3.Error, match="nowhere"):
        migrator.migrate(connection, directory)

    assert migrator.current_version(connection) == 1
    assert "a" in tables(connection)
    assert "b" not in tables(connection)
    write(directory, "0002_bad.sql", "CREATE TABLE b (x);")
    assert migrator.migrate(connection, directory) == 2


def test_two_files_with_the_same_number_are_rejected(
    connection: sqlite3.Connection, tmp_path: Path
) -> None:
    directory = tmp_path / "migrations"
    write(directory, "0001_a.sql", "CREATE TABLE a (x);")
    write(directory, "0001_b.sql", "CREATE TABLE b (x);")

    with pytest.raises(ValueError, match="0001"):
        migrator.migrate(connection, directory)


def test_transaction_rolls_back_on_error(connection: sqlite3.Connection) -> None:
    connection.execute("CREATE TABLE t (x)")

    def interrupted() -> None:
        with transaction(connection):
            connection.execute("INSERT INTO t VALUES (1)")
            raise RuntimeError("ngắt giữa chừng")

    with pytest.raises(RuntimeError, match="ngắt giữa chừng"):
        interrupted()

    assert connection.execute("SELECT count(*) FROM t").fetchone()[0] == 0
    with transaction(connection):
        connection.execute("INSERT INTO t VALUES (2)")
    assert connection.execute("SELECT x FROM t").fetchone()[0] == 2


def test_a_file_that_is_not_a_database_is_not_left_open(tmp_path: Path) -> None:
    path = tmp_path / "broken.db"
    path.write_bytes(b"not a database" * 100)

    with pytest.raises(sqlite3.DatabaseError):
        connect(path)

    path.unlink()  # Windows chỉ cho xóa khi không còn kết nối nào giữ file.
