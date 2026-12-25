"""Cài `LearnedStateRepository` trên SQLite. Chỉ thêm; cơ sở dữ liệu từ chối sửa và xóa."""

import json
import sqlite3
from collections.abc import Sequence
from typing import Any

from stock_analysis.adapters.storage.sqlite.connection import SqliteDatabase, transaction
from stock_analysis.core.learned import LearnedState, StateEvent

_STATE_COLUMNS = (
    "state_id",
    "model_spec_version",
    "parent_id",
    "cutoff",
    "params",
    "guards",
    "data_fingerprint",
    "n_samples",
    "run_id",
    "code_version",
    "created_at",
)
_JSON = ("params", "guards")


def _insert_events(connection: sqlite3.Connection, events: Sequence[StateEvent]) -> None:
    connection.executemany(
        "INSERT INTO learned_state_events (state_id, kind, actor, at, note) VALUES (?, ?, ?, ?, ?)",
        [(e.state_id, e.kind, e.actor, e.at.isoformat(), e.note) for e in events],
    )


class SqliteLearnedStates(SqliteDatabase):
    """Lưu trạng thái học và nhật ký duyệt trong SQLite."""

    def save_learned_state(self, state: LearnedState, events: Sequence[StateEvent]) -> bool:
        values: dict[str, Any] = state.model_dump(mode="json")
        for name in _JSON:
            values[name] = json.dumps(values[name], ensure_ascii=False, sort_keys=True)
        marks = ", ".join("?" * len(_STATE_COLUMNS))
        with transaction(self.connection) as connection:
            exists = connection.execute(
                "SELECT 1 FROM learned_states WHERE state_id = ?", (state.state_id,)
            ).fetchone()
            if exists is not None:
                return False
            connection.execute(
                f"INSERT INTO learned_states ({', '.join(_STATE_COLUMNS)}) VALUES ({marks})",
                [values[name] for name in _STATE_COLUMNS],
            )
            _insert_events(connection, events)
        return True

    def save_state_events(self, events: Sequence[StateEvent]) -> None:
        with transaction(self.connection) as connection:
            _insert_events(connection, events)

    def load_learned_states(self, *, model_spec_version: str | None = None) -> list[LearnedState]:
        clause, params = (
            ("", [])
            if model_spec_version is None
            else (" WHERE model_spec_version = ?", [model_spec_version])
        )
        rows = self.connection.execute(
            f"SELECT * FROM learned_states{clause} ORDER BY rowid", params
        )
        return [
            LearnedState.model_validate(
                {**dict(row), **{name: json.loads(row[name]) for name in _JSON}}
            )
            for row in rows
        ]

    def load_state_events(self) -> list[StateEvent]:
        rows = self.connection.execute("SELECT * FROM learned_state_events ORDER BY event_id")
        return [StateEvent.model_validate(dict(row)) for row in rows]
