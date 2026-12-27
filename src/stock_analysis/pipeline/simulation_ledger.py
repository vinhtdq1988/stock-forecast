"""Tạo và nhận diện bản sao cơ sở dữ liệu dùng cho mô phỏng (spec 004, FR-009).

Nguồn được mở chỉ đọc. Bản sao có bảng `simulation_ledger` ghi nguồn và lúc tách; cơ sở dữ liệu thật
không có bảng này, nên mọi lệnh mô phỏng từ chối nó.
"""

import sqlite3
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from stock_analysis.core.errors import ConfigError

_MARK = "simulation_ledger"


@dataclass(frozen=True)
class CopyMark:
    """Dấu của bản sao: file nguồn và lúc tách."""

    source: str
    created_at: datetime


def _open_read_only(path: Path) -> sqlite3.Connection:
    return sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True, timeout=30)


def _has_mark(connection: sqlite3.Connection) -> bool:
    found = connection.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", (_MARK,)
    )
    return found.fetchone() is not None


def _remove(path: Path) -> None:
    for suffix in ("", "-wal", "-shm", "-journal"):
        path.with_name(path.name + suffix).unlink(missing_ok=True)


def create_copy(source: Path, target: Path, *, at: datetime) -> None:
    """Chép `source` thành `target` và ghi dấu. Lỗi giữa chừng thì không để lại file nào."""
    if not source.is_file():
        raise ConfigError(f"Không có cơ sở dữ liệu nguồn {source.as_posix()}")
    if source.resolve() == target.resolve():
        raise ConfigError(
            "Bản sao trùng với cơ sở dữ liệu nguồn. Hãy thêm `--config config/simulation.yaml`"
        )
    if target.exists():
        raise ConfigError(
            f"Bản sao {target.as_posix()} đã có nên không ghi đè. Muốn tách lại thì tự chuyển file "
            "cũ đi chỗ khác, vì nó giữ số biến thể đã thử"
        )
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(f"{target.name}.tmp")
    _remove(temporary)
    try:
        with closing(_open_read_only(source)) as origin, closing(sqlite3.connect(temporary)) as new:
            if _has_mark(origin):
                raise ConfigError(f"{source.as_posix()} đã là một bản sao, không phải dữ liệu thật")
            origin.backup(new)
            # Bỏ chế độ WAL để mọi dữ liệu nằm trong đúng một file trước khi đổi tên.
            new.execute("PRAGMA journal_mode = DELETE")
            new.execute(f"CREATE TABLE {_MARK} (source TEXT NOT NULL, created_at TEXT NOT NULL)")
            new.execute(
                f"INSERT INTO {_MARK} VALUES (?, ?)", (source.resolve().as_posix(), at.isoformat())
            )
            new.commit()
        temporary.rename(target)
    except sqlite3.Error as error:
        raise ConfigError(f"Không chép được {source.as_posix()}: {error}") from error
    finally:
        _remove(temporary)


def require_copy(path: Path) -> CopyMark:
    """Dấu của bản sao tại `path`; không phải bản sao thì báo `ConfigError`. Chỉ đọc."""
    if not path.is_file():
        raise ConfigError(
            f"Chưa có bản sao {path.as_posix()}. Hãy tạo bằng `sa simulate init --from <file> "
            "--config config/simulation.yaml`"
        )
    with closing(_open_read_only(path)) as connection:
        row = (
            connection.execute(f"SELECT source, created_at FROM {_MARK}").fetchone()
            if _has_mark(connection)
            else None
        )
    if row is None:
        raise ConfigError(
            f"{path.as_posix()} không phải bản sao dùng cho mô phỏng. Hãy thêm "
            "`--config config/simulation.yaml`, hoặc tạo bản sao bằng `sa simulate init`"
        )
    return CopyMark(row[0], datetime.fromisoformat(row[1]))
