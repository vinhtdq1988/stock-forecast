"""Migration `0015`: dòng tiền, độ rộng toàn sàn và số liệu quý."""

import shutil
import sqlite3
from collections.abc import Iterator
from pathlib import Path

import pytest

from stock_analysis.adapters.storage.sqlite import migrator
from stock_analysis.adapters.storage.sqlite.connection import connect
from tests.contract.test_migrator_0011 import INSERTS, KEPT, rows, seed
from tests.contract.test_migrator_0012 import EXPERIMENT, NEW_ROWS, schema

FLOW = "INSERT INTO flow_daily VALUES ('MBB', '2024-01-02', 1.5, NULL, NULL, 'x', '2024-01-03')"
BREADTH = "INSERT INTO market_breadth_daily VALUES ('2024-01-02', 200, 100, 50, 'x', '2024-01-03')"
REPORT = (
    "INSERT INTO fundamentals_quarterly "
    "VALUES ('MBB', '2023Q4', '2024-01-30', 10.0, 100.0, 'x', '2024-01-31')"
)
TABLES = {"flow_daily": FLOW, "market_breadth_daily": BREADTH, "fundamentals_quarterly": REPORT}


@pytest.fixture
def old(tmp_path: Path) -> Iterator[sqlite3.Connection]:
    """Kho ở bản 14 có đủ dữ liệu."""
    directory = tmp_path / "migrations_v14"
    directory.mkdir()
    for path in migrator.MIGRATIONS_DIR.glob("*.sql"):
        if int(path.name[:4]) <= 14:
            shutil.copy(path, directory / path.name)
    connection = connect(tmp_path / "db" / "test.db")
    assert migrator.migrate(connection, directory) == 14
    seed(connection)
    for statement in (*INSERTS.values(), EXPERIMENT, *NEW_ROWS.values()):
        connection.execute(statement)
    connection.commit()
    yield connection
    connection.close()


def test_upgrading_from_version_14_only_adds_three_tables(
    old: sqlite3.Connection, tmp_path: Path
) -> None:
    # Chỉ nâng đến bản 15, để các migration sau này không làm sai phép kiểm.
    directory = tmp_path / "migrations_v14"
    [added] = migrator.MIGRATIONS_DIR.glob("0015_*.sql")
    shutil.copy(added, directory / added.name)
    kept = [*KEPT, *INSERTS, *NEW_ROWS]
    before = {name: rows(old, name) for name in kept}
    objects = {kind: set(schema(old, kind)) for kind in ("table", "view", "trigger", "index")}

    assert migrator.migrate(old, directory) == 15

    assert {name: rows(old, name) for name in kept} == before
    assert set(schema(old, "table")) - objects["table"] == set(TABLES)
    for kind, names in objects.items():
        assert names <= set(schema(old, kind))
    assert old.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize("bad", ["NULL", "''", "'30/01/2024'"])
def test_a_quarter_without_a_publication_date_is_rejected(
    old: sqlite3.Connection, bad: str
) -> None:
    migrator.migrate(old)

    with pytest.raises(sqlite3.IntegrityError):
        old.execute(REPORT.replace("'2024-01-30'", bad))


@pytest.mark.parametrize("table", TABLES)
def test_stored_rows_cannot_be_changed_deleted_or_replaced(
    old: sqlite3.Connection, table: str
) -> None:
    migrator.migrate(old)
    old.execute(TABLES[table])
    before = rows(old, table)

    for statement in (
        f"UPDATE {table} SET source = 'y'",
        f"DELETE FROM {table}",
        TABLES[table].replace("INSERT", "INSERT OR REPLACE"),
    ):
        with pytest.raises(sqlite3.IntegrityError):
            old.execute(statement)

    assert rows(old, table) == before


def test_a_revised_quarter_is_a_new_row(old: sqlite3.Connection) -> None:
    migrator.migrate(old)
    old.execute(REPORT)

    old.execute(REPORT.replace("2024-01-30", "2024-03-30"))

    assert len(rows(old, "fundamentals_quarterly")) == 2
