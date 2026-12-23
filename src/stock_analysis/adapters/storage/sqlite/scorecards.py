"""Cài `ScorecardRepository` trên SQLite.

Khác `forecasts` và `forecast_outcomes`, bảng này được thay: snapshot là số liệu dẫn xuất, tính
lại được từ dự báo và kết quả vốn bất biến. Mỗi `(data_day, model_spec_version)` chỉ có một dòng.
"""

import json
import sqlite3

from stock_analysis.adapters.storage.sqlite.connection import SqliteDatabase, transaction
from stock_analysis.core.models import ScorecardSnapshot
from stock_analysis.core.ports import SnapshotWrite

_COLUMNS = (
    "data_day",
    "model_spec_version",
    "backtest_run_id",
    "outcomes_digest",
    "payload",
    "run_id",
    "code_version",
    "created_at",
)
_SELECT = f"SELECT snapshot_id, {', '.join(_COLUMNS)} FROM scorecard_snapshots"


class SqliteScorecards(SqliteDatabase):
    """Lưu bảng điểm chụp mỗi ngày trong SQLite."""

    def save_snapshot(self, snapshot: ScorecardSnapshot) -> SnapshotWrite:
        values = snapshot.model_dump(mode="json")
        row = [
            json.dumps(values[name], ensure_ascii=False, sort_keys=True)
            if name == "payload"
            else values[name]
            for name in _COLUMNS
        ]
        with transaction(self.connection) as connection:
            found = connection.execute(
                "SELECT snapshot_id, outcomes_digest FROM scorecard_snapshots "
                "WHERE data_day = ? AND model_spec_version = ?",
                (values["data_day"], values["model_spec_version"]),
            ).fetchone()
            if found is None:
                connection.execute(
                    f"INSERT INTO scorecard_snapshots ({', '.join(_COLUMNS)}) "
                    f"VALUES ({', '.join('?' * len(_COLUMNS))})",
                    row,
                )
                return "inserted"
            if found["outcomes_digest"] == snapshot.outcomes_digest:
                return "unchanged"
            assignments = ", ".join(f"{name} = ?" for name in _COLUMNS)
            connection.execute(
                f"UPDATE scorecard_snapshots SET {assignments} WHERE snapshot_id = ?",
                [*row, found["snapshot_id"]],
            )
            return "replaced"

    def latest_snapshot(self, model_spec_version: str | None = None) -> ScorecardSnapshot | None:
        clause, params = _filter(model_spec_version)
        row = self.connection.execute(
            f"{_SELECT}{clause} ORDER BY data_day DESC, snapshot_id DESC LIMIT 1", params
        ).fetchone()
        return None if row is None else _snapshot(row)

    def list_snapshots(self, *, model_spec_version: str | None = None) -> list[ScorecardSnapshot]:
        clause, params = _filter(model_spec_version)
        rows = self.connection.execute(
            f"{_SELECT}{clause} ORDER BY data_day, model_spec_version", params
        )
        return [_snapshot(row) for row in rows]


def _filter(model_spec_version: str | None) -> tuple[str, list[str]]:
    if model_spec_version is None:
        return "", []
    return " WHERE model_spec_version = ?", [model_spec_version]


def _snapshot(row: sqlite3.Row) -> ScorecardSnapshot:
    values = dict(row)
    values["payload"] = json.loads(values["payload"])
    return ScorecardSnapshot.model_validate(values)
