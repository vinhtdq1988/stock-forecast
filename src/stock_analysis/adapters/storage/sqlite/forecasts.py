"""Cài `ForecastRepository` trên SQLite. Chỉ thêm; cơ sở dữ liệu từ chối sửa và xóa."""

import json
import sqlite3
from collections.abc import Sequence
from datetime import date
from typing import Any

from stock_analysis.adapters.storage.sqlite.connection import SqliteDatabase, transaction
from stock_analysis.core.models import (
    Forecast,
    ForecastExplanation,
    ForecastRole,
    RawFile,
    Signal,
)

_EXPLANATION_COLUMNS = ("forecast_id", "lang", "text", "template_version", "backfilled")
# Số mã dự báo tối đa trong một câu `IN (...)`.
_BATCH = 500
_SIGNAL_COLUMNS = (
    "signal_id",
    "run_id",
    "symbol",
    "as_of_date",
    "analyzer_id",
    "analyzer_version",
    "horizon",
    "direction",
    "strength",
    "confidence",
    "probs",
    "rationale",
    "metadata",
)
_FORECAST_COLUMNS = (
    "forecast_id",
    "run_id",
    "symbol",
    "as_of_date",
    "horizon",
    "p_up",
    "p_side",
    "p_down",
    "label",
    "uncertain",
    "confidence",
    "agreement",
    "key_levels",
    "contributions",
    "aggregator_id",
    "label_rule",
    "ref_close",
    "data_cutoff",
    "calibrated",
    "safe_mode",
    "role",
    "experiment_id",
    "regime",
    "learned_state_version",
    "model_spec_version",
    "config_version",
    "code_version",
    "code_dirty",
    "input_hash",
    "raw_files_until",
    "created_at",
    "live_eligible",
)
_FORECAST_JSON = ("key_levels", "contributions", "label_rule")
# Các trường nguồn gốc mà dự báo phải có trước khi lưu.
_REQUIRED = (
    "forecast_id",
    "run_id",
    "model_spec_version",
    "config_version",
    "code_version",
    "input_hash",
    "raw_files_until",
    "created_at",
)
_ORDER = "ORDER BY julianday(created_at), rowid"
# View không có `rowid`, nên dùng `forecast_id` để xếp khi cùng thời điểm.
_VIEW_ORDER = "ORDER BY julianday(created_at), forecast_id"


def _insert(table: str, columns: Sequence[str]) -> str:
    """Tên bảng và cột là hằng số ở trên, không lấy từ dữ liệu vào."""
    return f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({', '.join('?' * len(columns))})"


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True)


def _where(conditions: dict[str, Any]) -> tuple[str, list[Any]]:
    used = {name: value for name, value in conditions.items() if value is not None}
    clause = " AND ".join(f"{name} = ?" for name in used)
    return (f" WHERE {clause}" if clause else ""), list(used.values())


def _day(value: date | None) -> str | None:
    return None if value is None else value.isoformat()


class SqliteForecasts(SqliteDatabase):
    """Lưu tín hiệu và dự báo trong SQLite; không có thao tác sửa hay xóa."""

    def save_forecasts(
        self,
        run_id: str,
        signals: Sequence[Signal],
        forecasts: Sequence[Forecast],
        explanations: Sequence[ForecastExplanation] = (),
    ) -> None:
        for signal in signals:
            if signal.signal_id is None:
                raise ValueError(f"Tín hiệu {signal.analyzer_id} chưa có signal_id")
        for forecast in forecasts:
            missing = [name for name in _REQUIRED if getattr(forecast, name) is None]
            if missing:
                raise ValueError(f"Dự báo {forecast.symbol} thiếu: {', '.join(missing)}")

        signal_rows = []
        for signal in signals:
            values = signal.model_dump(mode="json")
            values["run_id"] = run_id
            values["probs"] = None if values["probs"] is None else _json(values["probs"])
            values["rationale"] = _json(values["rationale"])
            values["metadata"] = _json(values["metadata"])
            signal_rows.append([values[name] for name in _SIGNAL_COLUMNS])

        forecast_rows = []
        links = []
        for forecast in forecasts:
            values = forecast.model_dump(mode="json")
            for name in _FORECAST_JSON:
                values[name] = _json(values[name])
            forecast_rows.append([values[name] for name in _FORECAST_COLUMNS])
            links += [(forecast.forecast_id, signal_id) for signal_id in forecast.signals_ref]

        with transaction(self.connection) as connection:
            connection.executemany(_insert("signals", _SIGNAL_COLUMNS), signal_rows)
            connection.executemany(_insert("forecasts", _FORECAST_COLUMNS), forecast_rows)
            connection.executemany(_insert("forecast_signals", ("forecast_id", "signal_id")), links)
            connection.executemany(
                _insert("forecast_explanations", _EXPLANATION_COLUMNS),
                _explanation_rows(explanations),
            )

    def save_explanations(self, explanations: Sequence[ForecastExplanation]) -> None:
        with transaction(self.connection) as connection:
            connection.executemany(
                _insert("forecast_explanations", _EXPLANATION_COLUMNS),
                _explanation_rows(explanations),
            )

    def load_explanations(self, forecast_ids: Sequence[str]) -> list[ForecastExplanation]:
        found: list[ForecastExplanation] = []
        # Theo lô, vì SQLite giới hạn số tham số của một câu lệnh.
        for start in range(0, len(forecast_ids), _BATCH):
            chunk = list(forecast_ids[start : start + _BATCH])
            marks = ", ".join("?" * len(chunk))
            rows = self.connection.execute(
                f"SELECT {', '.join(_EXPLANATION_COLUMNS)} FROM forecast_explanations "
                f"WHERE forecast_id IN ({marks}) ORDER BY rowid",
                chunk,
            )
            found += [
                ForecastExplanation.model_validate(
                    {**dict(row), "backfilled": bool(row["backfilled"])}
                )
                for row in rows
            ]
        return found

    def load_signals(
        self,
        *,
        symbol: str | None = None,
        as_of: date | None = None,
        run_id: str | None = None,
        signal_ids: Sequence[str] | None = None,
    ) -> list[Signal]:
        clause, params = _where({"symbol": symbol, "as_of_date": _day(as_of), "run_id": run_id})
        if signal_ids is not None:
            joiner = " AND" if clause else " WHERE"
            clause += f"{joiner} signal_id IN ({', '.join('?' * len(signal_ids))})"
            params += list(signal_ids)
        rows = self.connection.execute(f"SELECT * FROM signals{clause} ORDER BY rowid", params)
        return [_signal(row) for row in rows]

    def load_forecasts(
        self,
        *,
        forecast_id: str | None = None,
        symbol: str | None = None,
        as_of: date | None = None,
        run_id: str | None = None,
        role: ForecastRole | None = "champion",
    ) -> list[Forecast]:
        clause, params = _where(
            {
                "role": role,
                "forecast_id": forecast_id,
                "symbol": symbol,
                "as_of_date": _day(as_of),
                "run_id": run_id,
            }
        )
        return self._forecasts(f"SELECT * FROM forecasts{clause} {_ORDER}", params)

    def scoring_forecasts(
        self,
        *,
        model_spec_version: str | None = None,
        symbol: str | None = None,
        as_of: date | None = None,
        role: ForecastRole | None = "champion",
    ) -> list[Forecast]:
        clause, params = _where(
            {
                "role": role,
                "model_spec_version": model_spec_version,
                "symbol": symbol,
                "as_of_date": _day(as_of),
            }
        )
        return self._forecasts(f"SELECT * FROM scoring_forecasts{clause} {_VIEW_ORDER}", params)

    def forecast_sources(self, forecast_id: str) -> list[RawFile]:
        rows = self.connection.execute(
            "SELECT r.* FROM raw_files r JOIN forecasts f ON f.forecast_id = ? "
            "WHERE julianday(r.fetched_at) <= julianday(f.raw_files_until) "
            "ORDER BY julianday(r.fetched_at), r.file_id",
            (forecast_id,),
        )
        return [RawFile.model_validate(dict(row)) for row in rows]

    def _forecasts(self, query: str, params: list[Any]) -> list[Forecast]:
        rows = self.connection.execute(query, params).fetchall()
        references: dict[str, list[str]] = {}
        for link in self.connection.execute(
            "SELECT forecast_id, signal_id FROM forecast_signals ORDER BY rowid"
        ):
            references.setdefault(link["forecast_id"], []).append(link["signal_id"])
        return [_forecast(row, references.get(row["forecast_id"], [])) for row in rows]


def _explanation_rows(explanations: Sequence[ForecastExplanation]) -> list[list[Any]]:
    return [
        [
            item.forecast_id,
            item.lang,
            item.text,
            item.template_version,
            int(item.backfilled),
        ]
        for item in explanations
    ]


def _signal(row: sqlite3.Row) -> Signal:
    values = dict(row)
    del values["run_id"]
    values["probs"] = None if values["probs"] is None else json.loads(values["probs"])
    values["rationale"] = json.loads(values["rationale"])
    values["metadata"] = json.loads(values["metadata"])
    return Signal.model_validate(values)


def _forecast(row: sqlite3.Row, signal_ids: list[str]) -> Forecast:
    return forecast_from_values(dict(row), signal_ids)


def forecast_from_values(values: dict[str, Any], signal_ids: list[str]) -> Forecast:
    """Dựng `Forecast` từ các cột của bảng `forecasts` (hoặc view `scoring_forecasts`)."""
    values = dict(values)
    for name in _FORECAST_JSON:
        values[name] = json.loads(values[name])
    for name in ("uncertain", "calibrated", "safe_mode", "code_dirty", "live_eligible"):
        values[name] = bool(values[name])
    return Forecast.model_validate({**values, "signals_ref": signal_ids})
