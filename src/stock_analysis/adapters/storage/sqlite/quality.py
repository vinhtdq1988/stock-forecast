"""Cài `QualityRepository` trên SQLite."""

from collections.abc import Sequence

from stock_analysis.adapters.storage.sqlite.connection import SqliteDatabase, transaction
from stock_analysis.core.models import QualityIssue

_ISSUE = ("run_id", "symbol", "date", "rule", "severity", "value", "message")
# `ON CONFLICT` chỉ bỏ qua dòng trùng khóa duy nhất; vi phạm ràng buộc khác vẫn báo lỗi.
_INSERT = (
    f"INSERT INTO data_quality_issues ({', '.join(_ISSUE)}) "
    f"VALUES ({', '.join('?' * len(_ISSUE))}) "
    "ON CONFLICT (run_id, symbol, date, rule) DO NOTHING"
)


class SqliteQuality(SqliteDatabase):
    """Lưu các vấn đề chất lượng dữ liệu trong SQLite."""

    def save_issues(self, issues: Sequence[QualityIssue]) -> None:
        records = [issue.model_dump(mode="json") for issue in issues]
        with transaction(self.connection) as connection:
            connection.executemany(_INSERT, [[r[name] for name in _ISSUE] for r in records])

    def load_issues(
        self, *, run_id: str | None = None, symbol: str | None = None
    ) -> list[QualityIssue]:
        used = {
            name: value
            for name, value in (("run_id", run_id), ("symbol", symbol))
            if value is not None
        }
        where = " AND ".join(f"{name} = ?" for name in used)
        query = "SELECT * FROM data_quality_issues" + (f" WHERE {where}" if where else "")
        rows = self.connection.execute(f"{query} ORDER BY symbol, date, rule", list(used.values()))
        return [QualityIssue.model_validate(dict(row)) for row in rows]
