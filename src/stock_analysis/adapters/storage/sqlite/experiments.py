"""Cài `ExperimentRepository` trên SQLite. Cơ sở dữ liệu từ chối sửa bằng chứng."""

import json
import sqlite3
from collections.abc import Collection
from typing import Any

from stock_analysis.adapters.storage.sqlite.connection import SqliteDatabase
from stock_analysis.core.models import BacktestRun, Experiment, HoldoutUsage

_EXPERIMENT_COLUMNS = (
    "experiment_id",
    "registered_at",
    "hypothesis",
    "spec_diff",
    "success_criteria",
    "data_region",
    "registered_thresholds",
    "registered_spec",
    "status",
    "result",
    "decision",
)
# Các cột đổi được; ngưỡng, mã và thời điểm đăng ký thì không.
_EDITABLE = (
    "hypothesis",
    "spec_diff",
    "success_criteria",
    "data_region",
    "status",
    "result",
    "decision",
)
_RUN_COLUMNS = (
    "run_id",
    "experiment_id",
    "config_version",
    "model_spec_version",
    "code_version",
    "seed",
    "data_hash",
    "raw_files_until",
    "period",
    "windows",
    "status",
    "result_hash",
    "metrics",
    "artifacts_path",
    "created_at",
)
_USAGE_COLUMNS = ("window_id", "experiment_id", "run_id", "config_version", "opened_at")


def _insert(table: str, columns: tuple[str, ...]) -> str:
    """Tên bảng và cột là hằng số ở trên, không lấy từ dữ liệu vào."""
    return f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({', '.join('?' * len(columns))})"


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True)


def _experiment_values(experiment: Experiment) -> dict[str, Any]:
    values = experiment.model_dump(mode="json")
    values["data_region"] = _json(values["data_region"])
    if values["registered_thresholds"] is not None:
        values["registered_thresholds"] = _json(values["registered_thresholds"])
    return values


def _experiment(row: sqlite3.Row) -> Experiment:
    values = dict(row)
    values["data_region"] = json.loads(values["data_region"])
    if values["registered_thresholds"] is not None:
        values["registered_thresholds"] = json.loads(values["registered_thresholds"])
    return Experiment.model_validate(values)


def _run(row: sqlite3.Row) -> BacktestRun:
    values = dict(row)
    values["windows"] = json.loads(values["windows"])
    values["metrics"] = json.loads(values["metrics"])
    return BacktestRun.model_validate(values)


class SqliteExperiments(SqliteDatabase):
    """Lưu sổ thí nghiệm, lần chạy backtest và lần mở cửa sổ khóa trong SQLite."""

    def create_experiment(self, experiment: Experiment) -> None:
        values = _experiment_values(experiment)
        self.connection.execute(
            _insert("experiments", _EXPERIMENT_COLUMNS),
            [values[name] for name in _EXPERIMENT_COLUMNS],
        )

    def get_experiment(self, experiment_id: str) -> Experiment | None:
        row = self.connection.execute(
            "SELECT * FROM experiments WHERE experiment_id = ?", (experiment_id,)
        ).fetchone()
        return None if row is None else _experiment(row)

    def list_experiments(self) -> list[Experiment]:
        rows = self.connection.execute(
            "SELECT * FROM experiments ORDER BY julianday(registered_at), rowid"
        )
        return [_experiment(row) for row in rows]

    def update_experiment(self, experiment: Experiment) -> None:
        values = _experiment_values(experiment)
        assignments = ", ".join(f"{name} = ?" for name in _EDITABLE)
        self.connection.execute(
            f"UPDATE experiments SET {assignments} WHERE experiment_id = ?",
            [*(values[name] for name in _EDITABLE), experiment.experiment_id],
        )

    def save_backtest_run(self, run: BacktestRun) -> None:
        values = run.model_dump(mode="json")
        values["windows"] = _json(values["windows"])
        values["metrics"] = _json(values["metrics"])
        self.connection.execute(
            _insert("backtest_runs", _RUN_COLUMNS), [values[name] for name in _RUN_COLUMNS]
        )

    def get_backtest_run(self, run_id: str) -> BacktestRun | None:
        row = self.connection.execute(
            "SELECT * FROM backtest_runs WHERE run_id = ?", (run_id,)
        ).fetchone()
        return None if row is None else _run(row)

    def list_backtest_runs(self, *, experiment_id: str | None = None) -> list[BacktestRun]:
        where = "" if experiment_id is None else " WHERE experiment_id = ?"
        params = () if experiment_id is None else (experiment_id,)
        rows = self.connection.execute(
            f"SELECT * FROM backtest_runs{where} ORDER BY julianday(created_at), rowid", params
        )
        return [_run(row) for row in rows]

    def count_variants(
        self, experiment_id: str, *, adding: str | Collection[str] | None = None
    ) -> tuple[int, int]:
        rows = self.connection.execute(
            "SELECT experiment_id, model_spec_version, metrics FROM backtest_runs"
        ).fetchall()
        extra = {adding} if isinstance(adding, str) else set(adding or ())
        own: set[str] = set()
        everything: set[str] = set()
        for row in rows:
            found = {row["model_spec_version"]}
            measured = json.loads(row["metrics"]).get("variant_specs")
            if isinstance(measured, list):
                found |= {str(spec) for spec in measured}
            everything |= found
            if row["experiment_id"] == experiment_id:
                own |= found
        # Một bộ quy tắc mua bán là một biến thể; các mức chi phí của nó có chung `rule_hash`.
        for row in self.connection.execute(
            "SELECT DISTINCT experiment_id, rule_hash FROM simulation_runs"
        ):
            everything.add(row["rule_hash"])
            if row["experiment_id"] == experiment_id:
                own.add(row["rule_hash"])
        return len(own | extra), len(everything | extra)

    def record_holdout(self, usage: HoldoutUsage) -> HoldoutUsage:
        values = usage.model_dump(mode="json")
        cursor = self.connection.execute(
            _insert("holdout_usage", _USAGE_COLUMNS), [values[name] for name in _USAGE_COLUMNS]
        )
        return usage.model_copy(update={"usage_id": cursor.lastrowid})

    def list_holdout_usage(self) -> list[HoldoutUsage]:
        rows = self.connection.execute("SELECT * FROM holdout_usage ORDER BY usage_id")
        return [HoldoutUsage.model_validate(dict(row)) for row in rows]
