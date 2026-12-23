"""Cài `ReconcileRepository` trên SQLite. Bảng chỉ-thêm: trigger chặn sửa và xóa."""

import json
import sqlite3
from collections.abc import Sequence
from datetime import datetime
from typing import Any

from stock_analysis.adapters.storage.sqlite.connection import SqliteDatabase, transaction
from stock_analysis.core.models import ReconcileResult

# Tên cột là hằng số, không lấy từ dữ liệu vào.
_PLAIN = (
    "symbol",
    "source_a",
    "source_b",
    "date_from",
    "date_to",
    "sessions",
    "compared",
    "only_a",
    "only_b",
    "close_mismatch",
    "volume_mismatch",
    "missing_rate",
    "mismatch_rate",
    "verdict",
    "median_ratio",
)
_COLUMNS = ("run_id", *_PLAIN, "worst", "thresholds", "created_at")
_SELECT = f"SELECT {', '.join(_COLUMNS)} FROM reconciliation_results"


class SqliteReconciliations(SqliteDatabase):
    """Lưu kết quả đối chiếu giữa các nguồn."""

    def save_results(
        self, run_id: str, results: Sequence[ReconcileResult], *, at: datetime
    ) -> None:
        rows = [self._row(run_id, result, at) for result in results]
        with transaction(self.connection) as connection:
            connection.executemany(
                f"INSERT INTO reconciliation_results ({', '.join(_COLUMNS)}) "
                f"VALUES ({', '.join('?' * len(_COLUMNS))})",
                rows,
            )

    def latest_results(self, symbol: str) -> list[ReconcileResult]:
        newest = self.connection.execute(
            "SELECT run_id FROM reconciliation_results WHERE symbol = ? "
            "ORDER BY created_at DESC, run_id DESC LIMIT 1",
            (symbol,),
        ).fetchone()
        if newest is None:
            return []
        rows = self.connection.execute(
            f"{_SELECT} WHERE symbol = ? AND run_id = ? ORDER BY source_a, source_b",
            (symbol, newest["run_id"]),
        )
        return [_result(row) for row in rows]

    @staticmethod
    def _row(run_id: str, result: ReconcileResult, at: datetime) -> list[Any]:
        values = result.model_dump(mode="json")
        plain = [values[name] for name in _PLAIN]
        worst = json.dumps(values["worst"], ensure_ascii=False, sort_keys=True)
        thresholds = json.dumps(values["thresholds"], ensure_ascii=False, sort_keys=True)
        return [run_id, *plain, worst, thresholds, at.isoformat()]


def _result(row: sqlite3.Row) -> ReconcileResult:
    values = dict(row)
    values["worst"] = json.loads(values["worst"])
    values["thresholds"] = json.loads(values["thresholds"])
    return ReconcileResult.model_validate(values)
