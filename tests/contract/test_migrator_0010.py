"""Migration `0010`: thêm `experiments.registered_spec`, giữ nguyên dòng cũ, không cho sửa."""

import shutil
import sqlite3
from collections.abc import Iterator
from pathlib import Path

import pytest

from stock_analysis.adapters.storage.sqlite import migrator
from stock_analysis.adapters.storage.sqlite.connection import connect

STAMP = "2026-12-01T00:00:00+00:00"


@pytest.fixture
def connection(tmp_path: Path) -> Iterator[sqlite3.Connection]:
    """Cơ sở dữ liệu phiên bản 9 đã có một thí nghiệm."""
    old = tmp_path / "migrations_v9"
    old.mkdir()
    for path in migrator.MIGRATIONS_DIR.glob("*.sql"):
        if int(path.name[:4]) <= 9:
            shutil.copy(path, old / path.name)
    database = connect(tmp_path / "db" / "test.db")
    assert migrator.migrate(database, old) == 9
    database.execute(
        "INSERT INTO experiments (experiment_id, registered_at, hypothesis, spec_diff, "
        "success_criteria, data_region, status) VALUES ('a', ?, 'h', '', 'c', '[]', 'registered')",
        (STAMP,),
    )
    database.commit()
    yield database
    database.close()


def rows(connection: sqlite3.Connection) -> list[tuple[object, ...]]:
    sql = (
        "SELECT experiment_id, registered_at, hypothesis, success_criteria, status "
        "FROM experiments ORDER BY 1"
    )
    return [tuple(row) for row in connection.execute(sql)]


def test_upgrading_from_version_9_keeps_every_experiment(connection: sqlite3.Connection) -> None:
    before = rows(connection)

    assert migrator.migrate(connection) == migrator.latest_version() == 11

    assert rows(connection) == before
    assert [row[0] for row in before] == ["a", "exploration"]
    specs = connection.execute("SELECT registered_spec FROM experiments")
    assert [row[0] for row in specs] == [None, None]


def test_the_registered_spec_cannot_be_changed(connection: sqlite3.Connection) -> None:
    migrator.migrate(connection)

    with pytest.raises(sqlite3.DatabaseError, match="không được sửa"):
        connection.execute("UPDATE experiments SET registered_spec = 'x' WHERE experiment_id = 'a'")
