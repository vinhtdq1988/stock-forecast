"""Migration `0013`: nhật ký gửi thông báo và loại sự kiện giám sát `sequential`."""

import shutil
import sqlite3
from collections.abc import Iterator
from pathlib import Path

import pytest

from stock_analysis.adapters.storage.sqlite import migrator
from stock_analysis.adapters.storage.sqlite.connection import connect
from tests.contract.test_migrator_0011 import INSERTS, KEPT, STAMP, rows, seed
from tests.contract.test_migrator_0012 import EXPERIMENT, NEW_ROWS, schema

EVENT = (
    "INSERT INTO monitor_events (kind, key, session, payload, at) "
    f"VALUES ('{{kind}}', 'k', '2026-12-01', '{{{{}}}}', '{STAMP}')"
)


def notification(
    *, day: str = "2026-12-01", kind: str = "degradation", subject: str = "h5", channel: str = "a"
) -> str:
    return (
        "INSERT INTO notifications (day, kind, subject, channel, status, attempts, created_at, "
        f"updated_at) VALUES ('{day}', '{kind}', '{subject}', '{channel}', 'pending', 1, "
        f"'{STAMP}', '{STAMP}')"
    )


@pytest.fixture
def old_directory(tmp_path: Path) -> Path:
    target = tmp_path / "migrations_v12"
    target.mkdir()
    for path in migrator.MIGRATIONS_DIR.glob("*.sql"):
        if int(path.name[:4]) <= 12:
            shutil.copy(path, target / path.name)
    return target


@pytest.fixture
def old(tmp_path: Path, old_directory: Path) -> Iterator[sqlite3.Connection]:
    """Kho ở bản 12 có đủ dữ liệu, kể cả bảng tự học và challenger."""
    connection = connect(tmp_path / "db" / "test.db")
    assert migrator.migrate(connection, old_directory) == 12
    seed(connection)
    for statement in (*INSERTS.values(), EXPERIMENT, *NEW_ROWS.values()):
        connection.execute(statement)
    connection.commit()
    yield connection
    connection.close()


@pytest.fixture
def upgraded(old: sqlite3.Connection) -> sqlite3.Connection:
    migrator.migrate(old)
    return old


def test_upgrading_from_version_12_keeps_every_row(old: sqlite3.Connection) -> None:
    before = {name: rows(old, name) for name in (*KEPT, *INSERTS, *NEW_ROWS)}
    assert before["monitor_events"]

    assert migrator.migrate(old) == migrator.latest_version()

    assert {name: rows(old, name) for name in before} == before
    assert old.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize("kind", ["view", "trigger", "index"])
def test_views_triggers_and_indexes_are_kept(old: sqlite3.Connection, kind: str) -> None:
    before = schema(old, kind)

    migrator.migrate(old)

    after = schema(old, kind)
    assert {name: after.get(name) for name in before} == before


def test_monitor_events_accept_sequential_and_stay_append_only(
    upgraded: sqlite3.Connection,
) -> None:
    upgraded.execute(EVENT.format(kind="sequential"))

    with pytest.raises(sqlite3.IntegrityError):
        upgraded.execute(EVENT.format(kind="made_up"))
    with pytest.raises(sqlite3.DatabaseError, match="không được sửa"):
        upgraded.execute("UPDATE monitor_events SET key = 'x'")
    with pytest.raises(sqlite3.DatabaseError, match="không được xóa"):
        upgraded.execute("DELETE FROM monitor_events")


def test_new_event_ids_continue_after_the_old_ones(old: sqlite3.Connection) -> None:
    last = old.execute("SELECT max(event_id) FROM monitor_events").fetchone()[0]

    migrator.migrate(old)
    old.execute(EVENT.format(kind="sequential"))

    assert old.execute("SELECT max(event_id) FROM monitor_events").fetchone()[0] == last + 1


def test_a_notification_is_unique_per_day_kind_subject_and_channel(
    upgraded: sqlite3.Connection,
) -> None:
    upgraded.execute(notification())

    with pytest.raises(sqlite3.IntegrityError):
        upgraded.execute(notification())
    for other in (
        notification(day="2026-12-02"),
        notification(kind="safe_mode"),
        notification(subject="h20"),
        notification(channel="b"),
    ):
        upgraded.execute(other)
    assert upgraded.execute("SELECT count(*) FROM notifications").fetchone()[0] == 5


def test_a_notification_has_a_known_status_and_cannot_be_deleted(
    upgraded: sqlite3.Connection,
) -> None:
    upgraded.execute(notification())
    for status in ("sent", "failed", "unknown"):
        upgraded.execute(f"UPDATE notifications SET status = '{status}'")

    with pytest.raises(sqlite3.IntegrityError):
        upgraded.execute("UPDATE notifications SET status = 'maybe'")
    with pytest.raises(sqlite3.DatabaseError, match="không được xóa"):
        upgraded.execute("DELETE FROM notifications")
