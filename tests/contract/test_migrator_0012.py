"""Migration `0012`: dự báo challenger, ba bảng challenger và promotion, loại cảnh báo mới."""

import shutil
import sqlite3
from collections.abc import Iterator
from pathlib import Path

import pytest

from stock_analysis.adapters.storage.sqlite import migrator
from stock_analysis.adapters.storage.sqlite.connection import connect
from tests.contract.test_migrator_0011 import (
    INSERTS,
    KEPT,
    STAMP,
    forecast_sql,
    forecasts,
    insert_alert,
    rows,
    seed,
)

LEARNING_TABLES = tuple(INSERTS)
NEW_KINDS = (
    "degradation",
    "degradation_warn",
    "challenger_failed",
    "training_failed",
    "notify_failed",
    "extra_data_missing",
)
EXPERIMENT = (
    "INSERT INTO experiments (experiment_id, registered_at, hypothesis, spec_diff, "
    "success_criteria, data_region, status) "
    f"VALUES ('e1', '{STAMP}', 'h', '', 'c', '[]', 'registered')"
)
NEW_ROWS = {
    "challengers": (
        "INSERT INTO challengers (model_spec_version, experiment_id, overlay, created_at) "
        f"VALUES ('new', 'e1', '{{}}', '{STAMP}')"
    ),
    "challenger_events": (
        "INSERT INTO challenger_events (model_spec_version, experiment_id, kind, actor, at) "
        f"VALUES ('new', 'e1', 'opened', 'me', '{STAMP}')"
    ),
    "promotions": (
        "INSERT INTO promotions (promotion_id, old_spec, new_spec, experiment_id, overlay, "
        "conditions, approver, note, at, effective_from) VALUES "
        f"(1, 'spec', 'new', 'e1', '{{}}', '[]', 'me', 'lý do', '{STAMP}', '2026-12-02')"
    ),
}


@pytest.fixture
def old_directory(tmp_path: Path) -> Path:
    target = tmp_path / "migrations_v11"
    target.mkdir()
    for path in migrator.MIGRATIONS_DIR.glob("*.sql"):
        if int(path.name[:4]) <= 11:
            shutil.copy(path, target / path.name)
    return target


@pytest.fixture
def connection(tmp_path: Path) -> Iterator[sqlite3.Connection]:
    database = connect(tmp_path / "db" / "test.db")
    yield database
    database.close()


@pytest.fixture
def old(connection: sqlite3.Connection, old_directory: Path) -> sqlite3.Connection:
    """Kho ở bản 11 có đủ dữ liệu, kể cả các bảng tự học."""
    assert migrator.migrate(connection, old_directory) == 11
    seed(connection)
    for statement in INSERTS.values():
        connection.execute(statement)
    connection.commit()
    return connection


@pytest.fixture
def upgraded(old: sqlite3.Connection) -> sqlite3.Connection:
    migrator.migrate(old)
    old.execute(EXPERIMENT)
    return old


def schema(connection: sqlite3.Connection, kind: str) -> dict[str, str]:
    found = connection.execute(
        "SELECT name, sql FROM sqlite_master WHERE type = ? AND sql IS NOT NULL", (kind,)
    )
    return {row[0]: " ".join(row[1].split()) for row in found}


def challenger_sql(name: str, *, role: str = "challenger", experiment: str = "'e1'") -> str:
    return (
        forecast_sql(name)
        .replace("learned_state_version)", "learned_state_version, experiment_id)")
        .replace("'champion'", f"'{role}'")
        .replace("0, 0, NULL)", f"0, 0, NULL, {experiment})")
    )


# --- T003: dữ liệu cũ giữ nguyên ---


def test_upgrading_from_version_11_keeps_every_row(old: sqlite3.Connection) -> None:
    before = {name: rows(old, name) for name in (*KEPT, *LEARNING_TABLES)}
    old_forecasts = forecasts(old)
    old_scoring = forecasts(old, "scoring_forecasts")
    ids = [tuple(r) for r in old.execute("SELECT rowid, forecast_id FROM forecasts")]

    assert migrator.migrate(old) == migrator.latest_version()

    assert {name: rows(old, name) for name in before} == before
    now = forecasts(old)
    assert [{key: row[key] for key in old_forecasts[0]} for row in now] == old_forecasts
    assert {(row["role"], row["experiment_id"]) for row in now} == {("champion", None)}
    scoring = forecasts(old, "scoring_forecasts")
    assert [{key: row[key] for key in old_scoring[0]} for row in scoring] == old_scoring
    assert [r["outcome_id"] for r in old.execute("SELECT * FROM scoring_outcomes")] == ["o1"]
    assert [tuple(r) for r in old.execute("SELECT rowid, forecast_id FROM forecasts")] == ids
    assert old.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize("kind", ["view", "trigger", "index"])
def test_views_triggers_and_indexes_are_kept(old: sqlite3.Connection, kind: str) -> None:
    before = schema(old, kind)

    migrator.migrate(old)

    after = schema(old, kind)
    assert {name: after.get(name) for name in before} == before


def test_the_open_alert_keeps_its_id_and_stays_unique(upgraded: sqlite3.Connection) -> None:
    assert upgraded.execute("SELECT alert_id FROM alerts").fetchone()[0] == 7
    with pytest.raises(sqlite3.IntegrityError):
        insert_alert(upgraded, "data_stale", "data")


# --- T004: cấu trúc mới ---


def test_a_challenger_forecast_needs_an_experiment(upgraded: sqlite3.Connection) -> None:
    upgraded.execute(challenger_sql("c1"))
    row = upgraded.execute("SELECT * FROM forecasts WHERE forecast_id = 'c1'").fetchone()
    assert (row["role"], row["experiment_id"]) == ("challenger", "e1")

    for name, options in {
        "c2": {"experiment": "NULL"},
        "c3": {"role": "champion"},
        "c4": {"role": "other"},
        "c5": {"experiment": "'missing'"},
    }.items():
        with pytest.raises(sqlite3.IntegrityError):
            upgraded.execute(challenger_sql(name, **options))


def test_both_roles_are_scored_separately(upgraded: sqlite3.Connection) -> None:
    upgraded.execute(challenger_sql("c1"))

    found = forecasts(upgraded, "scoring_forecasts")

    assert [row["forecast_id"] for row in found] == ["c1", "f1"]


@pytest.mark.parametrize("table", NEW_ROWS)
def test_the_new_tables_are_append_only(upgraded: sqlite3.Connection, table: str) -> None:
    upgraded.execute(NEW_ROWS["challengers"])
    if table != "challengers":
        upgraded.execute(NEW_ROWS[table])
    column = upgraded.execute(f"SELECT * FROM {table}").description[0][0]

    with pytest.raises(sqlite3.DatabaseError, match="không được sửa"):
        upgraded.execute(f"UPDATE {table} SET {column} = {column}")
    with pytest.raises(sqlite3.DatabaseError, match="không được xóa"):
        upgraded.execute(f"DELETE FROM {table}")
    with pytest.raises(sqlite3.DatabaseError, match="không được ghi đè"):
        upgraded.execute(f"INSERT OR REPLACE INTO {table} SELECT * FROM {table}")


def test_an_event_needs_a_challenger(upgraded: sqlite3.Connection) -> None:
    with pytest.raises(sqlite3.IntegrityError):
        upgraded.execute(NEW_ROWS["challenger_events"])


@pytest.mark.parametrize("kind", NEW_KINDS)
def test_the_new_alert_kinds_are_accepted(upgraded: sqlite3.Connection, kind: str) -> None:
    insert_alert(upgraded, kind)

    with pytest.raises(sqlite3.IntegrityError):
        insert_alert(upgraded, "made_up_kind")


def test_a_failure_halfway_undoes_the_whole_migration(
    old: sqlite3.Connection, old_directory: Path
) -> None:
    before = forecasts(old)
    script = (migrator.MIGRATIONS_DIR / "0012_challengers.sql").read_text(encoding="utf-8")
    (old_directory / "0012_challengers.sql").write_text(
        script + "\nINSERT INTO no_such_table VALUES (1);", encoding="utf-8"
    )

    with pytest.raises(sqlite3.Error):
        migrator.migrate(old, old_directory)

    assert migrator.current_version(old) == 11
    assert forecasts(old) == before
    assert "challengers" not in schema(old, "table")
