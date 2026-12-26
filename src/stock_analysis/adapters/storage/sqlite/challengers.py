"""Cài `ChallengerRepository` trên SQLite. Chỉ thêm; cơ sở dữ liệu từ chối sửa và xóa."""

import json
import sqlite3
from typing import Any

from stock_analysis.adapters.storage.sqlite.connection import transaction
from stock_analysis.adapters.storage.sqlite.experiments import SqliteExperiments
from stock_analysis.core.challenger import Challenger, ChallengerEvent, Promotion
from stock_analysis.core.models import Experiment

_CHALLENGER_COLUMNS = ("model_spec_version", "experiment_id", "overlay", "created_at")
_EVENT_COLUMNS = ("model_spec_version", "experiment_id", "kind", "actor", "at", "note")
_PROMOTION_COLUMNS = (
    "old_spec",
    "new_spec",
    "experiment_id",
    "overlay",
    "conditions",
    "approver",
    "note",
    "at",
    "effective_from",
)


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True)


def _insert(
    connection: sqlite3.Connection, table: str, columns: tuple[str, ...], values: dict[str, Any]
) -> None:
    """Tên bảng và cột là hằng số ở trên, không lấy từ dữ liệu vào."""
    connection.execute(
        f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({', '.join('?' * len(columns))})",
        [values[name] for name in columns],
    )


def _insert_event(connection: sqlite3.Connection, event: ChallengerEvent) -> None:
    _insert(connection, "challenger_events", _EVENT_COLUMNS, event.model_dump(mode="json"))


class SqliteChallengers(SqliteExperiments):
    """Lưu challenger, nhật ký mở đóng và promotion trong SQLite."""

    def save_challenger(self, challenger: Challenger, event: ChallengerEvent) -> None:
        values = challenger.model_dump(mode="json")
        values["overlay"] = _json(values["overlay"])
        with transaction(self.connection) as connection:
            exists = connection.execute(
                "SELECT 1 FROM challengers WHERE model_spec_version = ? AND experiment_id = ?",
                challenger.key,
            ).fetchone()
            if exists is None:
                _insert(connection, "challengers", _CHALLENGER_COLUMNS, values)
            _insert_event(connection, event)

    def save_challenger_event(self, event: ChallengerEvent) -> None:
        with transaction(self.connection) as connection:
            _insert_event(connection, event)

    def load_challengers(self) -> list[Challenger]:
        rows = self.connection.execute("SELECT * FROM challengers ORDER BY rowid")
        return [
            Challenger.model_validate({**dict(row), "overlay": json.loads(row["overlay"])})
            for row in rows
        ]

    def load_challenger_events(self) -> list[ChallengerEvent]:
        rows = self.connection.execute("SELECT * FROM challenger_events ORDER BY event_id")
        return [ChallengerEvent.model_validate(dict(row)) for row in rows]

    def save_promotion(
        self, promotion: Promotion, experiment: Experiment, event: ChallengerEvent
    ) -> None:
        values = promotion.model_dump(mode="json")
        for name in ("overlay", "conditions"):
            values[name] = _json(values[name])
        with transaction(self.connection) as connection:
            _insert(connection, "promotions", _PROMOTION_COLUMNS, values)
            self.update_experiment(experiment)
            _insert_event(connection, event)

    def load_promotions(self) -> list[Promotion]:
        rows = self.connection.execute("SELECT * FROM promotions ORDER BY promotion_id")
        return [
            Promotion.model_validate(
                {
                    **dict(row),
                    "overlay": json.loads(row["overlay"]),
                    "conditions": json.loads(row["conditions"]),
                }
            )
            for row in rows
        ]
