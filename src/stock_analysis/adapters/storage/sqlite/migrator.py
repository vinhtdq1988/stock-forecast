"""Chạy các file SQL đánh số (`0001_ten.sql`), mỗi file một transaction.

Phiên bản hiện tại lưu trong `PRAGMA user_version`, được cập nhật cùng transaction với file.
"""

import re
import sqlite3
from pathlib import Path

MIGRATIONS_DIR = Path(__file__).resolve().parent / "migrations"
_FILE_NAME = re.compile(r"(\d{4})_\w+\.sql")


def _migrations(directory: Path) -> dict[int, Path]:
    found: dict[int, Path] = {}
    for path in sorted(directory.glob("*.sql")):
        match = _FILE_NAME.fullmatch(path.name)
        if match is None:
            raise ValueError(f"Tên file migration không đúng dạng 0001_ten.sql: {path.name}")
        number = int(match.group(1))
        if number in found:
            raise ValueError(f"Hai file migration cùng số {match.group(1)}")
        found[number] = path
    return dict(sorted(found.items()))


def latest_version(directory: Path = MIGRATIONS_DIR) -> int:
    return max(_migrations(directory), default=0)


def current_version(connection: sqlite3.Connection) -> int:
    version: int = connection.execute("PRAGMA user_version").fetchone()[0]
    return version


def migrate(connection: sqlite3.Connection, directory: Path = MIGRATIONS_DIR) -> int:
    """Chạy các file chưa áp dụng và trả về phiên bản sau cùng.

    File hỏng thì mọi thay đổi của file đó được hoàn tác; các file trước vẫn giữ.
    """
    for number, path in _migrations(directory).items():
        if number <= current_version(connection):
            continue
        script = path.read_text(encoding="utf-8")
        try:
            connection.executescript(
                f"BEGIN IMMEDIATE;\n{script}\n;PRAGMA user_version = {number};\nCOMMIT;"
            )
        except sqlite3.Error:
            if connection.in_transaction:
                connection.execute("ROLLBACK")
            raise
    return current_version(connection)
