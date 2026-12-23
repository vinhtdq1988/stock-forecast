"""Kết nối SQLite và transaction."""

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from stock_analysis.core.errors import ConfigError


def connect(path: Path, *, read_only: bool = False) -> sqlite3.Connection:
    """Mở cơ sở dữ liệu (tạo nếu chưa có), bật WAL và khóa ngoại.

    Kết nối ở chế độ tự commit; muốn gộp nhiều lệnh thì dùng `transaction`.

    `read_only` dành cho dashboard: file phải có sẵn (không tạo file hay thư mục), không đổi chế
    độ nhật ký, và `PRAGMA query_only` làm cơ sở dữ liệu từ chối mọi lệnh ghi.
    """
    if read_only:
        if not path.is_file():
            raise ConfigError(
                f"Cơ sở dữ liệu {path.as_posix()} chưa có. Chạy pipeline (`sa run daily`) để tạo "
                "trước; dashboard chỉ đọc nên không tự tạo."
            )
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path, isolation_level=None, timeout=30)
    connection.row_factory = sqlite3.Row
    try:
        if read_only:
            connection.execute("PRAGMA query_only = ON")
        else:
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
    """Một file SQLite; chỉ mở (và tạo file) khi thực sự dùng tới.

    `read_only=True`: chỉ đọc (xem `connect`); lớp con kiểm tra thêm trong `_check_opened`.
    """

    def __init__(self, path: Path, *, read_only: bool = False) -> None:
        self.path = path
        self.read_only = read_only
        self._connection: sqlite3.Connection | None = None

    @property
    def connection(self) -> sqlite3.Connection:
        if self._connection is None:
            opened = connect(self.path, read_only=self.read_only)
            try:
                if self.read_only:
                    self._check_opened(opened)
            except BaseException:
                opened.close()
                raise
            self._connection = opened
        return self._connection

    def _check_opened(self, connection: sqlite3.Connection) -> None:
        """Kiểm tra kết nối chỉ đọc vừa mở; lớp con báo lỗi nếu cơ sở dữ liệu không dùng được."""

    def exists(self) -> bool:
        return self.path.exists()

    def close(self) -> None:
        if self._connection is not None:
            self._connection.close()
            self._connection = None
