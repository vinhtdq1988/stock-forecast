"""Kết nối SQLite và transaction."""

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path


def connect(path: Path) -> sqlite3.Connection:
    """Mở cơ sở dữ liệu (tạo nếu chưa có), bật WAL và khóa ngoại.

    Kết nối ở chế độ tự commit; muốn gộp nhiều lệnh thì dùng `transaction`.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path, isolation_level=None, timeout=30)
    connection.row_factory = sqlite3.Row
    try:
        connection.execute("PRAGMA journal_mode = WAL")
        connection.execute("PRAGMA foreign_keys = ON")
    except sqlite3.Error:
        connection.close()
        raise
    return connection


@contextmanager
def transaction(connection: sqlite3.Connection) -> Iterator[sqlite3.Connection]:
    """Mọi lệnh trong khối cùng thành công, hoặc không lệnh nào có hiệu lực."""
    connection.execute("BEGIN IMMEDIATE")
    try:
        yield connection
    except BaseException:
        connection.execute("ROLLBACK")
        raise
    connection.execute("COMMIT")


class SqliteDatabase:
    """Một file SQLite; chỉ mở (và tạo file) khi thực sự dùng tới."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self._connection: sqlite3.Connection | None = None

    @property
    def connection(self) -> sqlite3.Connection:
        if self._connection is None:
            self._connection = connect(self.path)
        return self._connection

    def exists(self) -> bool:
        return self.path.exists()

    def close(self) -> None:
        if self._connection is not None:
            self._connection.close()
            self._connection = None
