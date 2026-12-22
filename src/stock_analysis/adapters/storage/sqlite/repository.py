"""`SqliteRepository`: ghép các phần lưu trữ thành một kho duy nhất."""

import sqlite3
from pathlib import Path

from stock_analysis.adapters.storage.sqlite import migrator
from stock_analysis.adapters.storage.sqlite.actions import SqliteActions
from stock_analysis.adapters.storage.sqlite.alerts import SqliteAlerts
from stock_analysis.adapters.storage.sqlite.bars import SqliteBars
from stock_analysis.adapters.storage.sqlite.experiments import SqliteExperiments
from stock_analysis.adapters.storage.sqlite.outcomes import SqliteOutcomes
from stock_analysis.adapters.storage.sqlite.quality import SqliteQuality
from stock_analysis.adapters.storage.sqlite.runs import SqliteRuns


class SqliteRepository(
    SqliteRuns,
    SqliteBars,
    SqliteActions,
    SqliteQuality,
    SqliteOutcomes,
    SqliteExperiments,
    SqliteAlerts,
):
    """Kho dữ liệu trên một file SQLite."""

    def migrate(self) -> int:
        """Tạo hoặc nâng cấp bảng, trả về phiên bản cấu trúc."""
        return migrator.migrate(self.connection)

    def schema_version(self) -> int:
        """Phiên bản cấu trúc hiện tại. Chưa có file thì là 0 và không tạo file."""
        return migrator.current_version(self.connection) if self.exists() else 0

    def latest_schema_version(self) -> int:
        return migrator.latest_version()

    def snapshot(self, to: Path) -> None:
        """Bản chụp nhất quán của cơ sở dữ liệu, bằng API sao lưu của SQLite (không chép file).

        Bản chụp đứng một mình: không ở chế độ WAL, nên không kèm file `-wal` và `-shm`.
        """
        to.parent.mkdir(parents=True, exist_ok=True)
        to.unlink(missing_ok=True)
        target = sqlite3.connect(to)
        try:
            self.connection.backup(target)
            target.execute("PRAGMA journal_mode = DELETE")
        finally:
            target.close()
