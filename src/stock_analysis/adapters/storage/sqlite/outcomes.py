"""Cài `OutcomeRepository` trên SQLite. Chỉ thêm; cơ sở dữ liệu từ chối sửa và xóa."""

import json
import sqlite3
from collections.abc import Sequence
from typing import Any

from stock_analysis.adapters.storage.sqlite.connection import transaction
from stock_analysis.adapters.storage.sqlite.forecasts import SqliteForecasts, forecast_from_values
from stock_analysis.core.models import (
    BaselineOutcome,
    Forecast,
    ForecastOutcome,
    ForecastRole,
    OutcomeBatch,
    ScoredForecast,
    SignalOutcome,
)

# Tiền tố đặt cho cột của kết quả trong truy vấn nối, để không đụng cột cùng tên của dự báo.
_OUTCOME_PREFIX = "o__"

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
        role: ForecastRole | None = "champion",
    ) -> list[ForecastOutcome]:
        if history:
            source, order = "forecast_outcomes", _ORDER
        else:
            source = "scoring_outcomes" if scoring_only else "current_outcomes"
            order = _VIEW_ORDER
        conditions: list[str] = []
        params: list[str] = []
        if forecast_id is not None:
            conditions.append("forecast_id = ?")
            params.append(forecast_id)
        if role is not None:
            conditions.append("forecast_id IN (SELECT forecast_id FROM forecasts WHERE role = ?)")
            params.append(role)
        clause = f" WHERE {' AND '.join(conditions)}" if conditions else ""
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

    def scoring_rows(
        self,
        *,
        model_spec_version: str | None = None,
        role: ForecastRole | None = "champion",
    ) -> list[ScoredForecast]:
        wanted = {"f.model_spec_version": model_spec_version, "f.role": role}
        used = {name: value for name, value in wanted.items() if value is not None}
        rows = self.connection.execute(_scoring_query(tuple(used)), list(used.values())).fetchall()
        return [_scored_forecast(row) for row in rows]

    def forecasts_without_outcome(
        self, *, symbol: str | None = None, role: ForecastRole | None = "champion"
    ) -> list[Forecast]:
        used = {
            name: value
            for name, value in {"f.symbol": symbol, "f.role": role}.items()
            if value is not None
        }
        clause = "".join(f" AND {name} = ?" for name in used)
        params: list[Any] = list(used.values())
        return self._forecasts(
            "SELECT f.* FROM forecasts f WHERE NOT EXISTS "
            f"(SELECT 1 FROM forecast_outcomes o WHERE o.forecast_id = f.forecast_id){clause} "
            "ORDER BY julianday(f.created_at), f.rowid",
            params,
        )


def _scoring_query(columns: Sequence[str]) -> str:
    """Một truy vấn nối: dự báo thật đầu tiên, kết quả `ok` hiện hành, baseline và phương pháp.

    `columns` là các cột phải bằng giá trị truyền vào; tên cột do `scoring_rows` đặt.
    Baseline và phương pháp gom thành JSON ngay trong câu lệnh, để không phải hỏi lại từng dòng.
    """
    outcome = ", ".join(f"o.{name} AS {_OUTCOME_PREFIX}{name}" for name in _OUTCOME_COLUMNS)
    baselines = ", ".join(f"'{name}', b.{name}" for name in _BASELINE_COLUMNS[1:])
    signals = ", ".join(f"'{name}', s.{name}" for name in _SIGNAL_COLUMNS[1:])
    where = f" WHERE {' AND '.join(f'{name} = ?' for name in columns)}" if columns else ""
    return (
        f"SELECT f.*, {outcome}, "
        f"(SELECT json_group_array(json_object({baselines})) FROM baseline_outcomes b "
        "WHERE b.outcome_id = o.outcome_id) AS baselines_json, "
        f"(SELECT json_group_array(json_object({signals})) FROM signal_outcomes s "
        "WHERE s.outcome_id = o.outcome_id) AS signals_json "
        "FROM scoring_outcomes o JOIN scoring_forecasts f ON f.forecast_id = o.forecast_id"
        f"{where} ORDER BY f.as_of_date, f.symbol, f.horizon, f.model_spec_version, f.forecast_id"
    )


def _scored_forecast(row: sqlite3.Row) -> ScoredForecast:
    names = row.keys()
    forecast = {
        name: row[name]
        for name in names
        if not name.startswith(_OUTCOME_PREFIX) and name not in ("baselines_json", "signals_json")
    }
    outcome = {
        name[len(_OUTCOME_PREFIX) :]: row[name]
        for name in names
        if name.startswith(_OUTCOME_PREFIX)
    }
    return ScoredForecast(
        forecast=forecast_from_values(forecast, []),
        outcome=_outcome_from(outcome),
        baselines=tuple(
            BaselineOutcome.model_validate(item) for item in json.loads(row["baselines_json"])
        ),
        signals=tuple(
            SignalOutcome.model_validate(
                _with_bools(item, ("hit", "directional_hit", "informative"))
            )
            for item in json.loads(row["signals_json"])
        ),
    )


def _with_bools(item: dict[str, Any], names: Sequence[str]) -> dict[str, Any]:
    """Đổi các cột 0/1 của SQLite thành đúng/sai; `None` giữ nguyên."""
    return {**item, **{name: None if item[name] is None else bool(item[name]) for name in names}}


def _outcome(row: sqlite3.Row) -> ForecastOutcome:
    return _outcome_from(dict(row))


def _outcome_from(values: dict[str, Any]) -> ForecastOutcome:
    found = _with_bools(values, ("hit", "directional_hit", "code_dirty"))
    found["data_snapshot"] = json.loads(found["data_snapshot"])
    return ForecastOutcome.model_validate(found)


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
