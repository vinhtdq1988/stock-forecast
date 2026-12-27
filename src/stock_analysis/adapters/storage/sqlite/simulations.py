"""Cài `SimulationRepository` trên SQLite. Chỉ thêm: không có hàm sửa hoặc xóa."""

import json
from collections.abc import Sequence

from stock_analysis.adapters.storage.sqlite.connection import SqliteDatabase, transaction
from stock_analysis.core.models import SimulationRun

_COLUMNS = tuple(SimulationRun.model_fields)
_INSERT = (
    f"INSERT INTO simulation_runs ({', '.join(_COLUMNS)}) VALUES ({', '.join('?' * len(_COLUMNS))})"
)


class SqliteSimulations(SqliteDatabase):
    """Lưu các lần mô phỏng chiến lược trong SQLite."""

    def save_simulation_runs(self, runs: Sequence[SimulationRun]) -> None:
        with transaction(self.connection) as connection:
            for run in runs:
                values = run.model_dump(mode="json")
                values["metrics"] = json.dumps(
                    values["metrics"], ensure_ascii=False, sort_keys=True
                )
                connection.execute(_INSERT, [values[name] for name in _COLUMNS])

    def load_simulation_runs(self, *, run_id: str | None = None) -> list[SimulationRun]:
        where = "" if run_id is None else " WHERE run_id = ?"
        rows = self.connection.execute(
            f"SELECT * FROM simulation_runs{where} ORDER BY rowid",
            () if run_id is None else (run_id,),
        )
        return [
            SimulationRun.model_validate({**dict(row), "metrics": json.loads(row["metrics"])})
            for row in rows
        ]
