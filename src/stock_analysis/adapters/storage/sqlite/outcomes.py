"""Cài `OutcomeRepository` trên SQLite. Chỉ thêm; cơ sở dữ liệu từ chối sửa và xóa."""

import json
import sqlite3
from collections.abc import Sequence
from typing import Any

from stock_analysis.adapters.storage.sqlite.connection import transaction
from stock_analysis.adapters.storage.sqlite.forecasts import SqliteForecasts
from stock_analysis.core.models import (
    BaselineOutcome,
    Forecast,
    ForecastOutcome,
    OutcomeBatch,
    SignalOutcome,
)

_OUTCOME_COLUMNS = (
    "outcome_id",
    "forecast_id",
    "status",
    "reason",
    "target_date",
    "period_return",
    "thr",
    "actual",
    "hit",
    "directional_hit",
    "brier",
    "supersedes",
    "data_snapshot",
    "run_id",
    "code_version",
    "code_dirty",
    "evaluated_at",
)
_SIGNAL_COLUMNS = (
    "outcome_id",
    "signal_id",
    "analyzer_id",
    "direction",
    "hit",
    "directional_hit",
    "brier",
    "informative",
)
_BASELINE_COLUMNS = (
    "outcome_id",
    "baseline",
    "predicted_label",
    "p_up",
    "p_side",
    "p_down",
    "hit",
    "directional_hit",
    "brier",
)
# `julianday` quy mọi múi giờ về cùng một thời điểm; `rowid` giữ thứ tự ghi khi bằng nhau.
_ORDER = "ORDER BY julianday(evaluated_at), rowid"
# View không có `rowid`.
_VIEW_ORDER = "ORDER BY julianday(evaluated_at), outcome_id"


def _insert(table: str, columns: Sequence[str]) -> str:
    """Tên bảng và cột là hằng số ở trên, không lấy từ dữ liệu vào."""
    return f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({', '.join('?' * len(columns))})"


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True)


class SqliteOutcomes(SqliteForecasts):
    """Lưu kết quả chấm điểm trong SQLite; không có thao tác sửa hay xóa."""

    def save_outcomes(self, batches: Sequence[OutcomeBatch]) -> None:
        outcome_rows: list[list[Any]] = []
        signal_rows: list[list[Any]] = []
        baseline_rows: list[list[Any]] = []
        for item in batches:
            outcome = item.outcome
            if outcome.outcome_id is None:
                raise ValueError(f"Kết quả của dự báo {outcome.forecast_id} chưa có outcome_id")
            values = outcome.model_dump(mode="json")
            values["data_snapshot"] = _json(values["data_snapshot"])
            outcome_rows.append([values[name] for name in _OUTCOME_COLUMNS])
            for signal in item.signals:
                signal_values = signal.model_dump(mode="json") | {"outcome_id": outcome.outcome_id}
                signal_rows.append([signal_values[name] for name in _SIGNAL_COLUMNS])
            for baseline in item.baselines:
                base_values = baseline.model_dump(mode="json") | {"outcome_id": outcome.outcome_id}
                baseline_rows.append([base_values[name] for name in _BASELINE_COLUMNS])

        # Ghi từng dòng theo thứ tự nhận vào, để dòng thay thế thấy dòng cũ trong trigger.
        with transaction(self.connection) as connection:
            for row in outcome_rows:
                connection.execute(_insert("forecast_outcomes", _OUTCOME_COLUMNS), row)
            connection.executemany(_insert("signal_outcomes", _SIGNAL_COLUMNS), signal_rows)
            connection.executemany(_insert("baseline_outcomes", _BASELINE_COLUMNS), baseline_rows)

    def load_outcomes(
        self,
        *,
        forecast_id: str | None = None,
        scoring_only: bool = False,
        history: bool = False,
    ) -> list[ForecastOutcome]:
        if history:
            source, order = "forecast_outcomes", _ORDER
        else:
            source = "scoring_outcomes" if scoring_only else "current_outcomes"
            order = _VIEW_ORDER
        clause, params = (
            ("", []) if forecast_id is None else (" WHERE forecast_id = ?", [forecast_id])
        )
        rows = self.connection.execute(f"SELECT * FROM {source}{clause} {order}", params)
        return [_outcome(row) for row in rows.fetchall()]

    def load_signal_outcomes(self, outcome_id: str) -> list[SignalOutcome]:
        rows = self.connection.execute(
            "SELECT * FROM signal_outcomes WHERE outcome_id = ? ORDER BY rowid", (outcome_id,)
        )
        return [_signal(row) for row in rows.fetchall()]

    def load_baseline_outcomes(self, outcome_id: str) -> list[BaselineOutcome]:
        rows = self.connection.execute(
            "SELECT * FROM baseline_outcomes WHERE outcome_id = ? ORDER BY rowid", (outcome_id,)
        )
        return [_baseline(row) for row in rows.fetchall()]

    def forecasts_without_outcome(self, *, symbol: str | None = None) -> list[Forecast]:
        clause, params = ("", []) if symbol is None else (" AND f.symbol = ?", [symbol])
        return self._forecasts(
            "SELECT f.* FROM forecasts f WHERE NOT EXISTS "
            f"(SELECT 1 FROM forecast_outcomes o WHERE o.forecast_id = f.forecast_id){clause} "
            "ORDER BY julianday(f.created_at), f.rowid",
            params,
        )


def _outcome(row: sqlite3.Row) -> ForecastOutcome:
    values = dict(row)
    values["data_snapshot"] = json.loads(values["data_snapshot"])
    for name in ("hit", "directional_hit", "code_dirty"):
        values[name] = None if values[name] is None else bool(values[name])
    return ForecastOutcome.model_validate(values)


def _signal(row: sqlite3.Row) -> SignalOutcome:
    values = dict(row)
    del values["outcome_id"]
    for name in ("hit", "directional_hit", "informative"):
        values[name] = None if values[name] is None else bool(values[name])
    return SignalOutcome.model_validate(values)


def _baseline(row: sqlite3.Row) -> BaselineOutcome:
    values = dict(row)
    del values["outcome_id"]
    return BaselineOutcome.model_validate(values)
