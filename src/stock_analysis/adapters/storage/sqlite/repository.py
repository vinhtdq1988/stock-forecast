"""`SqliteRepository`: ghép các phần lưu trữ thành một kho duy nhất."""

from stock_analysis.adapters.storage.sqlite import migrator
from stock_analysis.adapters.storage.sqlite.actions import SqliteActions
from stock_analysis.adapters.storage.sqlite.bars import SqliteBars
from stock_analysis.adapters.storage.sqlite.experiments import SqliteExperiments
from stock_analysis.adapters.storage.sqlite.forecasts import SqliteForecasts
from stock_analysis.adapters.storage.sqlite.quality import SqliteQuality
from stock_analysis.adapters.storage.sqlite.runs import SqliteRuns


class SqliteRepository(
    SqliteRuns, SqliteBars, SqliteActions, SqliteQuality, SqliteForecasts, SqliteExperiments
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
