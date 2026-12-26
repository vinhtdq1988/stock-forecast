"""Migration `0011`: mở ba cột của `forecasts`, nhận cảnh báo mới, thêm năm bảng tự học (US6)."""

import shutil
import sqlite3
from collections.abc import Iterable, Iterator
from pathlib import Path

import pytest

from stock_analysis.adapters.storage.sqlite import migrator
from stock_analysis.adapters.storage.sqlite.connection import connect

STAMP = "2026-12-01T00:00:00+00:00"
KEPT = (
    "signals",
    "forecast_signals",
    "forecast_explanations",
    "forecast_outcomes",
    "signal_outcomes",
    "baseline_outcomes",
    "alerts",
)
NEW_COLUMNS = ("calibrated", "safe_mode", "learned_state_version")


@pytest.fixture
def old_directory(tmp_path: Path) -> Path:
    target = tmp_path / "migrations_v10"
    target.mkdir()
    for path in migrator.MIGRATIONS_DIR.glob("*.sql"):
        if int(path.name[:4]) <= 10:
            shutil.copy(path, target / path.name)
    return target


@pytest.fixture
def connection(tmp_path: Path) -> Iterator[sqlite3.Connection]:
    database = connect(tmp_path / "db" / "test.db")
    yield database
    database.close()


def forecast_sql(name: str, *, flags: str = "0, 0, NULL", live: int = 1) -> str:
    return f"""
        INSERT INTO forecasts (forecast_id, run_id, symbol, as_of_date, horizon, p_up, p_side,
            p_down, label, uncertain, confidence, agreement, key_levels, contributions,
            aggregator_id, label_rule, ref_close, data_cutoff, role, model_spec_version,
            config_version, code_version, code_dirty, input_hash, raw_files_until, created_at,
            live_eligible, calibrated, safe_mode, learned_state_version)
        VALUES ('{name}', 'r1', 'VCB', '2026-11-02', 'h5', 0.5, 0.3, 0.2, 'UP', 0, 0.5, 1.0,
            '{{}}', '[]', 'weighted_vote', '{{}}', 100.0, '2026-11-02', 'champion', 'spec',
            'cfg', 'code', 0, 'hash', '{STAMP}', '{STAMP}', {live}, {flags});
        """


def seed(connection: sqlite3.Connection) -> None:
    connection.executescript(
        f"""
        INSERT INTO instruments (symbol, exchange, name, sector, is_vn30, status)
        VALUES ('VCB', 'HOSE', '', 'bank', 1, 'active');
        INSERT INTO config_versions (config_version, model_spec_version, snapshot, first_seen_at)
        VALUES ('cfg', 'spec', '{{}}', '{STAMP}');
        INSERT INTO signals (signal_id, run_id, symbol, as_of_date, analyzer_id, analyzer_version,
            horizon, direction, strength, confidence, rationale, metadata)
        VALUES ('s1', 'r1', 'VCB', '2026-11-02', 'trend', '1', 'h5', 1, 0.5, 0.5, '[]', '{{}}');
        """
        + forecast_sql("f1")
        + forecast_sql("f2")
        + f"""
        INSERT INTO forecast_signals VALUES ('f1', 's1');
        INSERT INTO forecast_explanations (forecast_id, lang, text, template_version, backfilled)
        VALUES ('f1', 'vi', 'vì sao', 't1', 0);
        INSERT INTO forecast_outcomes (outcome_id, forecast_id, status, data_snapshot, run_id,
            code_version, code_dirty, evaluated_at)
        VALUES ('o1', 'f1', 'ok', '{{}}', 'r2', 'code', 0, '{STAMP}');
        INSERT INTO signal_outcomes (outcome_id, signal_id, analyzer_id, direction, informative)
        VALUES ('o1', 's1', 'trend', 1, 1);
        INSERT INTO baseline_outcomes (outcome_id, baseline, p_up, p_side, p_down)
        VALUES ('o1', 'random', 0.3, 0.4, 0.3);
        INSERT INTO alerts (alert_id, kind, subject, message, first_seen_at, last_seen_at,
            occurrences, status)
        VALUES (7, 'data_stale', 'data', 'dữ liệu cũ', '{STAMP}', '{STAMP}', 2, 'open');
        """
    )
    connection.commit()


def forecasts(connection: sqlite3.Connection, table: str = "forecasts") -> list[dict[str, object]]:
    """Theo tên cột, vì thứ tự cột được phép đổi."""
    return [dict(row) for row in connection.execute(f"SELECT * FROM {table} ORDER BY forecast_id")]


def only_columns(found: list[dict[str, object]], columns: Iterable[str]) -> list[dict[str, object]]:
    names = list(columns)
    return [{name: row[name] for name in names} for row in found]


def rows(connection: sqlite3.Connection, table: str) -> list[tuple[object, ...]]:
    return [tuple(row) for row in connection.execute(f"SELECT * FROM {table} ORDER BY 1, 2")]


@pytest.fixture
def upgraded(connection: sqlite3.Connection, old_directory: Path) -> sqlite3.Connection:
    assert migrator.migrate(connection, old_directory) == 10
    seed(connection)
    migrator.migrate(connection)
    return connection


def test_upgrading_from_version_10_keeps_every_row(
    connection: sqlite3.Connection, old_directory: Path
) -> None:
    assert migrator.migrate(connection, old_directory) == 10
    seed(connection)
    before = {name: rows(connection, name) for name in KEPT}
    old_forecasts = forecasts(connection)
    old_scoring = forecasts(connection, "scoring_forecasts")
    ids = connection.execute("SELECT rowid, forecast_id FROM forecasts").fetchall()

    assert migrator.migrate(connection) == migrator.latest_version()

    assert {name: rows(connection, name) for name in KEPT} == before
    # Migration sau được phép thêm cột, nên chỉ so các cột đã có.
    assert only_columns(forecasts(connection), old_forecasts[0]) == old_forecasts
    assert len(old_forecasts) == 2
    scoring = forecasts(connection, "scoring_forecasts")
    assert only_columns(scoring, old_scoring[0]) == old_scoring
    assert [row["forecast_id"] for row in old_scoring] == ["f1"]
    assert [tuple(r) for r in connection.execute("SELECT rowid, forecast_id FROM forecasts")] == [
        tuple(r) for r in ids
    ]
    assert connection.execute("PRAGMA foreign_key_check").fetchall() == []
    assert [r["outcome_id"] for r in connection.execute("SELECT * FROM scoring_outcomes")] == ["o1"]


def test_forecasts_still_cannot_be_changed(upgraded: sqlite3.Connection) -> None:
    with pytest.raises(sqlite3.DatabaseError, match="không được sửa"):
        upgraded.execute("UPDATE forecasts SET safe_mode = 1")
    with pytest.raises(sqlite3.DatabaseError, match="không được xóa"):
        upgraded.execute("DELETE FROM forecasts")
    with pytest.raises(sqlite3.DatabaseError, match="không được ghi đè"):
        upgraded.execute(forecast_sql("f1").replace("INSERT", "INSERT OR REPLACE"))


def test_the_open_alert_keeps_its_id_and_stays_unique(upgraded: sqlite3.Connection) -> None:
    assert upgraded.execute("SELECT alert_id FROM alerts").fetchone()[0] == 7
    with pytest.raises(sqlite3.IntegrityError):
        insert_alert(upgraded, "data_stale", "data")
    insert_alert(upgraded, "data_stale", "other")
    assert upgraded.execute("SELECT max(alert_id) FROM alerts").fetchone()[0] == 8


@pytest.mark.parametrize("flags", ["0, 0, NULL", "1, 0, 'state'", "0, 1, NULL", "1, 1, 'state'"])
def test_the_three_columns_accept_real_values(upgraded: sqlite3.Connection, flags: str) -> None:
    upgraded.execute(forecast_sql("new", flags=flags))

    row = upgraded.execute("SELECT * FROM forecasts WHERE forecast_id = 'new'").fetchone()
    assert row["calibrated"] == int(flags[0])


@pytest.mark.parametrize("flags", ["2, 0, NULL", "0, 2, NULL", "NULL, 0, NULL", "0, 0, ''"])
def test_other_values_are_rejected(upgraded: sqlite3.Connection, flags: str) -> None:
    with pytest.raises(sqlite3.IntegrityError):
        upgraded.execute(forecast_sql("new", flags=flags))


def insert_alert(connection: sqlite3.Connection, kind: str, subject: str = "x") -> None:
    connection.execute(
        "INSERT INTO alerts (kind, subject, message, first_seen_at, last_seen_at, occurrences, "
        "status) VALUES (?, ?, 'm', ?, ?, 1, 'open')",
        (kind, subject, STAMP, STAMP),
    )


@pytest.mark.parametrize(
    "kind", ["refit_rejected", "approval_overdue", "data_revised", "drift", "safe_mode"]
)
def test_the_five_new_alert_kinds_are_accepted(upgraded: sqlite3.Connection, kind: str) -> None:
    insert_alert(upgraded, kind)

    with pytest.raises(sqlite3.IntegrityError):
        insert_alert(upgraded, "made_up_kind")


INSERTS = {
    "learned_states": (
        "INSERT INTO learned_states VALUES "
        f"('a', 'spec', NULL, '2024-12-01', '{{}}', '[]', 'fp', 1, 'r', 'c', '{STAMP}')"
    ),
    "learned_state_events": (
        "INSERT INTO learned_state_events (state_id, kind, actor, at) "
        f"VALUES ('a', 'created', 'system', '{STAMP}')"
    ),
    "drift_references": (
        "INSERT INTO drift_references (model_spec_version, date_from, date_to, payload, "
        f"created_at) VALUES ('spec', '2020-01-01', '2024-12-31', '{{}}', '{STAMP}')"
    ),
    "monitor_events": (
        "INSERT INTO monitor_events (kind, key, session, payload, at) "
        f"VALUES ('measure', 'k', '2026-12-01', '{{}}', '{STAMP}')"
    ),
    "safe_mode_events": (
        "INSERT INTO safe_mode_events (kind, actor, reason, effective_from, keys, at) "
        f"VALUES ('enter', 'system', 'lý do', '2026-12-02', '[]', '{STAMP}')"
    ),
}


@pytest.mark.parametrize("table", INSERTS)
def test_the_new_tables_are_append_only(upgraded: sqlite3.Connection, table: str) -> None:
    upgraded.execute(INSERTS["learned_states"])
    if table != "learned_states":
        upgraded.execute(INSERTS[table])
    column = upgraded.execute(f"SELECT * FROM {table}").description[0][0]

    with pytest.raises(sqlite3.DatabaseError, match="không được sửa"):
        upgraded.execute(f"UPDATE {table} SET {column} = {column}")
    with pytest.raises(sqlite3.DatabaseError, match="không được xóa"):
        upgraded.execute(f"DELETE FROM {table}")


def test_a_state_cannot_be_replaced_and_an_event_needs_a_state(
    upgraded: sqlite3.Connection,
) -> None:
    upgraded.execute(INSERTS["learned_states"])

    with pytest.raises(sqlite3.DatabaseError, match="không được ghi đè"):
        upgraded.execute(INSERTS["learned_states"].replace("INSERT", "INSERT OR REPLACE"))
    with pytest.raises(sqlite3.IntegrityError):
        upgraded.execute(INSERTS["learned_state_events"].replace("'a'", "'missing'"))


def test_a_failure_halfway_undoes_the_whole_migration(
    connection: sqlite3.Connection, old_directory: Path
) -> None:
    assert migrator.migrate(connection, old_directory) == 10
    seed(connection)
    before = forecasts(connection)
    script = (migrator.MIGRATIONS_DIR / "0011_learning.sql").read_text(encoding="utf-8")
    (old_directory / "0011_learning.sql").write_text(
        script + "\nINSERT INTO no_such_table VALUES (1);", encoding="utf-8"
    )

    with pytest.raises(sqlite3.Error):
        migrator.migrate(connection, old_directory)

    assert migrator.current_version(connection) == 10
    assert forecasts(connection) == before
    assert [r["forecast_id"] for r in forecasts(connection, "scoring_forecasts")] == ["f1"]
    names = {r[0] for r in connection.execute("SELECT name FROM sqlite_master")}
    assert "learned_states" not in names
