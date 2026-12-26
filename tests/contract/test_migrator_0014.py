"""Migration `0014`: chế độ thị trường của dự báo."""

import shutil
import sqlite3
from collections.abc import Iterator
from pathlib import Path

import pytest

from stock_analysis.adapters.storage.sqlite import migrator
from stock_analysis.adapters.storage.sqlite.connection import connect
from stock_analysis.core.models import REGIMES
from tests.contract.test_migrator_0011 import INSERTS, KEPT, rows, seed
from tests.contract.test_migrator_0012 import EXPERIMENT, NEW_ROWS, schema


def columns(connection: sqlite3.Connection, table: str) -> list[str]:
    return [row[1] for row in connection.execute(f"PRAGMA table_info({table})")]


@pytest.fixture
def old(tmp_path: Path) -> Iterator[sqlite3.Connection]:
    """Kho ở bản 13 có đủ dữ liệu."""
    directory = tmp_path / "migrations_v13"
    directory.mkdir()
    for path in migrator.MIGRATIONS_DIR.glob("*.sql"):
        if int(path.name[:4]) <= 13:
            shutil.copy(path, directory / path.name)
    connection = connect(tmp_path / "db" / "test.db")
    assert migrator.migrate(connection, directory) == 13
    seed(connection)
    for statement in (*INSERTS.values(), EXPERIMENT, *NEW_ROWS.values()):
        connection.execute(statement)
    connection.commit()
    yield connection
    connection.close()


def copy_forecast(connection: sqlite3.Connection, name: str, regime: str | None) -> None:
    """Thêm một bản sao của dự báo đầu tiên với chế độ cho trước."""
    names = columns(connection, "forecasts")
    changed = {"forecast_id": "?", "regime": "?"}
    selected = ", ".join(changed.get(column, column) for column in names)
    values = [name if column == "forecast_id" else regime for column in names if column in changed]
    connection.execute(
        f"INSERT INTO forecasts ({', '.join(names)}) SELECT {selected} FROM forecasts LIMIT 1",
        values,
    )


def test_upgrading_from_version_13_keeps_every_row(old: sqlite3.Connection) -> None:
    kept = [name for name in (*KEPT, *INSERTS, *NEW_ROWS) if name != "forecasts"]
    before = {name: rows(old, name) for name in kept}
    names = ", ".join(columns(old, "forecasts"))
    forecasts = old.execute(f"SELECT {names} FROM forecasts").fetchall()
    assert forecasts

    assert migrator.migrate(old) == migrator.latest_version()

    assert {name: rows(old, name) for name in kept} == before
    after = old.execute(f"SELECT {names} FROM forecasts").fetchall()
    assert [tuple(row) for row in after] == [tuple(row) for row in forecasts]
    assert {row[0] for row in old.execute("SELECT regime FROM forecasts")} == {None}
    assert old.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize("kind", ["view", "trigger", "index"])
def test_views_triggers_and_indexes_are_kept(old: sqlite3.Connection, kind: str) -> None:
    before = set(schema(old, kind))

    migrator.migrate(old)

    assert before <= set(schema(old, kind))


def test_only_the_four_regimes_or_nothing_are_accepted(old: sqlite3.Connection) -> None:
    migrator.migrate(old)
    for number, regime in enumerate((*REGIMES, None)):
        copy_forecast(old, f"copy-{number}", regime)

    with pytest.raises(sqlite3.IntegrityError):
        copy_forecast(old, "copy-bad", "sideways")


def test_the_scoring_view_shows_the_new_column(old: sqlite3.Connection) -> None:
    assert "regime" not in columns(old, "scoring_forecasts")

    migrator.migrate(old)

    assert "regime" in columns(old, "scoring_forecasts")
