"""Cài `MonitorRepository` trên SQLite. Chỉ thêm; cơ sở dữ liệu từ chối sửa và xóa."""

import json
from collections.abc import Sequence
from typing import Any

from stock_analysis.adapters.storage.sqlite.connection import SqliteDatabase, transaction
from stock_analysis.core.learned import (
    DriftReference,
    MonitorEvent,
    MonitorEventKind,
    SafeModeEvent,
)


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True)


class SqliteMonitoring(SqliteDatabase):
    """Lưu tham chiếu drift, số đo mỗi phiên và sự kiện safe mode trong SQLite."""

    def save_drift_reference(self, reference: DriftReference) -> None:
        self.connection.execute(
            "INSERT INTO drift_references (model_spec_version, date_from, date_to, payload, "
            "created_at) VALUES (?, ?, ?, ?, ?)",
            (
                reference.model_spec_version,
                reference.date_from.isoformat(),
                reference.date_to.isoformat(),
                _json(reference.payload),
                reference.created_at.isoformat(),
            ),
        )

    def latest_drift_reference(self, model_spec_version: str) -> DriftReference | None:
        row = self.connection.execute(
            "SELECT * FROM drift_references WHERE model_spec_version = ? "
            "ORDER BY reference_id DESC LIMIT 1",
            (model_spec_version,),
        ).fetchone()
        if row is None:
            return None
        return DriftReference.model_validate({**dict(row), "payload": json.loads(row["payload"])})

    def save_monitor_events(self, events: Sequence[MonitorEvent]) -> None:
        with transaction(self.connection) as connection:
            connection.executemany(
                "INSERT INTO monitor_events (kind, key, session, payload, at) "
                "VALUES (?, ?, ?, ?, ?)",
                [
                    (e.kind, e.key, e.session.isoformat(), _json(e.payload), e.at.isoformat())
                    for e in events
                ],
            )

    def load_monitor_events(self, kind: MonitorEventKind | None = None) -> list[MonitorEvent]:
        clause, params = ("", []) if kind is None else (" WHERE kind = ?", [kind])
        rows = self.connection.execute(
            f"SELECT * FROM monitor_events{clause} ORDER BY event_id", params
        )
        return [
            MonitorEvent.model_validate({**dict(row), "payload": json.loads(row["payload"])})
            for row in rows
        ]

    def save_safe_mode_event(self, event: SafeModeEvent) -> None:
        self.connection.execute(
            "INSERT INTO safe_mode_events (kind, actor, reason, effective_from, keys, at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (
                event.kind,
                event.actor,
                event.reason,
                event.effective_from.isoformat(),
                _json(list(event.keys)),
                event.at.isoformat(),
            ),
        )

    def load_safe_mode_events(self) -> list[SafeModeEvent]:
        rows = self.connection.execute("SELECT * FROM safe_mode_events ORDER BY event_id")
        return [
            SafeModeEvent.model_validate({**dict(row), "keys": json.loads(row["keys"])})
            for row in rows
        ]
