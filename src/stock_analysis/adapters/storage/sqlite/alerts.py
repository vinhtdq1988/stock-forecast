"""Cài `AlertRepository` trên SQLite."""

from collections.abc import Collection
from datetime import datetime
from typing import Any

from stock_analysis.adapters.storage.sqlite.connection import SqliteDatabase, transaction
from stock_analysis.core.errors import ConfigError
from stock_analysis.core.models import Alert, AlertKind

_COLUMNS = (
    "alert_id",
    "kind",
    "subject",
    "message",
    "first_seen_at",
    "last_seen_at",
    "occurrences",
    "status",
    "resolved_at",
    "resolution",
)
# Tên cột là hằng số ở trên, không lấy từ dữ liệu vào.
_SELECT = f"SELECT {', '.join(_COLUMNS)} FROM alerts"


def _alert(row: Any) -> Alert:
    return Alert.model_validate(dict(row))


class SqliteAlerts(SqliteDatabase):
    """Lưu cảnh báo vận hành; index duy nhất có điều kiện gom cảnh báo trùng."""

    def raise_alert(self, kind: AlertKind, subject: str, message: str, *, at: datetime) -> Alert:
        stamp = at.isoformat()
        with transaction(self.connection):
            self.connection.execute(
                "INSERT INTO alerts (kind, subject, message, first_seen_at, last_seen_at, "
                "occurrences, status) VALUES (?, ?, ?, ?, ?, 1, 'open') "
                "ON CONFLICT (kind, subject) WHERE status = 'open' DO UPDATE SET "
                "message = excluded.message, last_seen_at = excluded.last_seen_at, "
                "occurrences = occurrences + 1",
                (kind, subject, message, stamp, stamp),
            )
            row = self.connection.execute(
                f"{_SELECT} WHERE kind = ? AND subject = ? AND status = 'open'", (kind, subject)
            ).fetchone()
        return _alert(row)

    def resolve_alerts(
        self, kind: AlertKind, subjects: Collection[str] | None, *, at: datetime
    ) -> list[Alert]:
        with transaction(self.connection):
            rows = self.connection.execute(
                f"{_SELECT} WHERE kind = ? AND status = 'open' ORDER BY alert_id", (kind,)
            ).fetchall()
            chosen = [row for row in rows if subjects is None or row["subject"] in subjects]
            closed = []
            for row in chosen:
                self._close(row["alert_id"], "auto", at)
                closed.append(self._get(row["alert_id"]))
        return closed

    def acknowledge(self, alert_id: int, *, at: datetime) -> Alert:
        with transaction(self.connection):
            found = self._find(alert_id)
            if found is None:
                raise ConfigError(f"Không có cảnh báo số {alert_id}")
            if found.status != "open":
                raise ConfigError(f"Cảnh báo số {alert_id} đã đóng")
            self._close(alert_id, "ack", at)
            return self._get(alert_id)

    def list_alerts(self, *, include_resolved: bool = False) -> list[Alert]:
        where = "" if include_resolved else " WHERE status = 'open'"
        rows = self.connection.execute(f"{_SELECT}{where} ORDER BY first_seen_at, alert_id")
        return [_alert(row) for row in rows]

    def _close(self, alert_id: int, resolution: str, at: datetime) -> None:
        self.connection.execute(
            "UPDATE alerts SET status = 'resolved', resolved_at = ?, resolution = ? "
            "WHERE alert_id = ?",
            (at.isoformat(), resolution, alert_id),
        )

    def _find(self, alert_id: int) -> Alert | None:
        row = self.connection.execute(f"{_SELECT} WHERE alert_id = ?", (alert_id,)).fetchone()
        return None if row is None else _alert(row)

    def _get(self, alert_id: int) -> Alert:
        found = self._find(alert_id)
        assert found is not None
        return found
