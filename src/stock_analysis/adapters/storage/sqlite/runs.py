"""Cài `RunRepository` trên SQLite."""

import json
from collections.abc import Sequence

from stock_analysis.adapters.storage.sqlite.connection import SqliteDatabase
from stock_analysis.core.models import ConfigVersion, RunRecord, RunStatus

_RUN_COLUMNS = (
    "run_id",
    "step",
    "symbol",
    "target_session",
    "trigger",
    "status",
    "started_at",
    "finished_at",
    "message",
    "actions_hash",
)
_KEY_COLUMNS = ("run_id", "step", "symbol")
# Tên cột là hằng số ở trên, không lấy từ dữ liệu vào.
_NAMES = ", ".join(f'"{name}"' for name in _RUN_COLUMNS)
_SELECT_RUNS = f"SELECT {_NAMES} FROM pipeline_runs"
_UPSERT_RUN = (
    f"INSERT INTO pipeline_runs ({_NAMES}) "
    f"VALUES ({', '.join('?' * len(_RUN_COLUMNS))}) "
    "ON CONFLICT (run_id, step, symbol) DO UPDATE SET "
    + ", ".join(f'"{n}" = excluded."{n}"' for n in _RUN_COLUMNS if n not in _KEY_COLUMNS)
)


class SqliteRuns(SqliteDatabase):
    """Lưu nhật ký các lần chạy và bản chụp cấu hình trong SQLite."""

    def save_run(self, record: RunRecord) -> None:
        values = record.model_dump(mode="json")
        self.connection.execute(_UPSERT_RUN, [values[name] for name in _RUN_COLUMNS])

    def get_run(self, run_id: str, step: str, symbol: str) -> RunRecord | None:
        found = self.list_runs(run_id=run_id, step=step, symbol=symbol)
        return found[0] if found else None

    def list_runs(
        self,
        *,
        run_id: str | None = None,
        step: str | None = None,
        symbol: str | None = None,
        status: RunStatus | None = None,
    ) -> Sequence[RunRecord]:
        conditions = {"run_id": run_id, "step": step, "symbol": symbol, "status": status}
        used = {name: value for name, value in conditions.items() if value is not None}
        where = " AND ".join(f"{name} = ?" for name in used)
        query = _SELECT_RUNS + (f" WHERE {where}" if where else "")
        rows = self.connection.execute(f"{query} ORDER BY started_at, rowid", list(used.values()))
        return [RunRecord.model_validate(dict(row)) for row in rows]

    def save_config_version(self, version: ConfigVersion) -> bool:
        values = version.model_dump(mode="json")
        cursor = self.connection.execute(
            "INSERT OR IGNORE INTO config_versions "
            "(config_version, model_spec_version, snapshot, first_seen_at) VALUES (?, ?, ?, ?)",
            (
                values["config_version"],
                values["model_spec_version"],
                json.dumps(values["snapshot"], ensure_ascii=False, sort_keys=True),
                values["first_seen_at"],
            ),
        )
        return cursor.rowcount == 1

    def get_config_version(self, config_version: str) -> ConfigVersion | None:
        row = self.connection.execute(
            "SELECT * FROM config_versions WHERE config_version = ?", (config_version,)
        ).fetchone()
        if row is None:
            return None
        return ConfigVersion.model_validate({**dict(row), "snapshot": json.loads(row["snapshot"])})
