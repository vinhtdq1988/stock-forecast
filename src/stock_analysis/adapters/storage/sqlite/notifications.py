"""Nhật ký gửi thông báo trên SQLite. Khóa duy nhất của bảng chống gửi trùng."""

from datetime import datetime, timedelta
from typing import Any

from stock_analysis.adapters.storage.sqlite.connection import SqliteDatabase, transaction
from stock_analysis.core.notification import (
    NotificationKey,
    NotificationRecord,
    NotificationStatus,
)

_WHERE = "WHERE day = ? AND kind = ? AND subject = ? AND channel = ?"


def _values(key: NotificationKey) -> tuple[str, str, str, str]:
    return key.day.isoformat(), key.kind, key.subject, key.channel


def _record(row: Any) -> NotificationRecord:
    data = dict(row)
    key = {name: data.pop(name) for name in ("day", "kind", "subject", "channel")}
    return NotificationRecord.model_validate({**data, "key": key})


class SqliteNotifications(SqliteDatabase):
    """Giữ chỗ trước khi gửi, rồi ghi kết quả."""

    def reserve_notification(
        self, key: NotificationKey, *, at: datetime, max_attempts: int, retry_after: timedelta
    ) -> bool:
        stamp = at.isoformat()
        with transaction(self.connection):
            # Khóa đã có thì chỉ nhận lại dòng chắc chắn chưa gửi, còn lượt thử hoặc đã chờ đủ.
            changed = self.connection.execute(
                "INSERT INTO notifications "
                "(day, kind, subject, channel, status, attempts, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, 'pending', 1, ?, ?) "
                "ON CONFLICT (day, kind, subject, channel) DO UPDATE SET "
                "status = 'pending', attempts = attempts + 1, updated_at = excluded.updated_at "
                "WHERE status = 'failed' "
                "AND (attempts < ? OR julianday(updated_at) <= julianday(?))",
                (*_values(key), stamp, stamp, max_attempts, (at - retry_after).isoformat()),
            )
            return changed.rowcount == 1

    def finish_notification(
        self, key: NotificationKey, status: NotificationStatus, detail: str, *, at: datetime
    ) -> None:
        with transaction(self.connection):
            changed = self.connection.execute(
                f"UPDATE notifications SET status = ?, detail = ?, updated_at = ? {_WHERE}",
                (status, detail, at.isoformat(), *_values(key)),
            )
            if changed.rowcount != 1:
                raise ValueError(f"Chưa giữ chỗ cho thông báo {key.kind} của kênh {key.channel}")

    def list_notifications(self) -> list[NotificationRecord]:
        rows = self.connection.execute(
            "SELECT day, kind, subject, channel, status, attempts, detail, created_at, updated_at "
            "FROM notifications ORDER BY notification_id"
        )
        return [_record(row) for row in rows]
