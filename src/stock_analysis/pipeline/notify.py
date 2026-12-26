"""Bước `notify`: gửi cảnh báo đang mở qua các kênh đang bật (spec 003, FR-019).

Mỗi kênh nhận một tin gom mọi cảnh báo chưa gửi. Chỗ được giữ trong nhật ký **trước** khi gửi, nên
chương trình dừng giữa chừng cũng không gửi trùng. Kênh lỗi mở cảnh báo `notify_failed` và không ảnh
hưởng kênh khác.
"""

import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Literal

from stock_analysis.config.schema import PushConfig
from stock_analysis.core.models import LANGUAGES, Alert, Language
from stock_analysis.core.notification import (
    NotificationKey,
    NotificationRecord,
    NotificationStatus,
    Notifier,
    NotSentError,
    UnknownDeliveryError,
    compose,
    notification_key,
    wanted,
)
from stock_analysis.core.ports import Clock, NotificationRepository
from stock_analysis.logging_setup import mask
from stock_analysis.reporting.disclaimer import ENGLISH, VIETNAMESE
from stock_analysis.reporting.locales import Locales

logger = logging.getLogger(__name__)

# Tin chắc chắn chưa gửi được thử lại mỗi chu kỳ trong `MAX_ATTEMPTS` lần đầu, sau đó thưa hơn.
# Không bỏ hẳn khi cảnh báo còn mở: mất mạng lâu thường đi cùng chính các cảnh báo cần gửi.
MAX_ATTEMPTS = 5
SLOW_RETRY = timedelta(hours=3)
CHANNELS = ("telegram", "email")
_DISCLAIMERS: dict[Language, str] = {"vi": VIETNAMESE, "en": ENGLISH}


@dataclass(frozen=True)
class ChannelResult:
    """Kết quả của một kênh; `idle` là không có gì mới để gửi."""

    status: Literal["sent", "failed", "unknown", "idle"]
    alerts: int = 0
    detail: str = ""


@dataclass
class NotifyResult:
    """Kết quả theo kênh; rỗng khi thông báo đẩy đang tắt."""

    channels: dict[str, ChannelResult] = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return all(item.status in ("sent", "idle") for item in self.channels.values())

    @property
    def summary(self) -> str:
        if not self.channels:
            return "thông báo đẩy đang tắt"
        return "; ".join(
            f"{name}: {item.status} ({item.alerts} cảnh báo)"
            + (f", {item.detail}" if item.detail else "")
            for name, item in self.channels.items()
        )


def enabled_channels(push: PushConfig) -> tuple[str, ...]:
    """Kênh được gửi: cần bật cả công tắc chung và công tắc của kênh."""
    on = {"telegram": push.telegram.enabled, "email": push.email.enabled}
    return tuple(name for name in CHANNELS if push.enabled and on[name])


def run_notify(
    *,
    repository: NotificationRepository,
    push: PushConfig,
    build: Callable[[str], Notifier],
    clock: Clock,
    timezone: str,
    locales: Locales,
) -> NotifyResult:
    """Gửi các cảnh báo đang mở chưa gửi. `build` chỉ được gọi khi kênh có tin cần gửi."""
    result = NotifyResult()
    for name in enabled_channels(push):
        alerts = wanted(repository.list_alerts(), push.min_severity)
        channel = _Channel(name, repository, clock, locales)
        found = channel.run(
            {notification_key(a, name, timezone=timezone): a for a in alerts}, build
        )
        result.channels[name] = found
        if found.status in ("failed", "unknown"):
            logger.warning(
                "kênh %s không gửi được: %s", name, found.detail, extra={"event": "notify_failed"}
            )
    return result


@dataclass
class _Channel:
    name: str
    repository: NotificationRepository
    clock: Clock
    locales: Locales

    def run(
        self, alerts: dict[NotificationKey, Alert], build: Callable[[str], Notifier]
    ) -> ChannelResult:
        interrupted = self._close_interrupted()
        rows, now = self._rows(), self.clock.now()
        new = {key: alert for key, alert in alerts.items() if _can_send(rows.get(key), now)}
        found = self._send(new, build) if new else ChannelResult("idle")
        if interrupted and found.status in ("sent", "idle"):
            found = ChannelResult(
                "unknown", interrupted, "chương trình dừng khi đang gửi, không rõ tin đã gửi chưa"
            )
        if found.status in ("failed", "unknown"):
            self.repository.raise_alert(
                "notify_failed",
                self.name,
                f"Kênh {self.name} không gửi được thông báo: {found.detail}. "
                "Xem cảnh báo bằng: sa alerts list",
                at=self.clock.now(),
            )
        elif not self._undelivered(alerts):
            self.repository.resolve_alerts("notify_failed", [self.name], at=self.clock.now())
        return found

    def _rows(self) -> dict[NotificationKey, NotificationRecord]:
        return {
            row.key: row
            for row in self.repository.list_notifications()
            if row.key.channel == self.name
        }

    def _undelivered(self, alerts: dict[NotificationKey, Alert]) -> bool:
        """Còn cảnh báo đang mở mà tin của nó chưa chắc đã tới."""
        rows = self._rows()
        return any(key in rows and rows[key].status != "sent" for key in alerts)

    def _close_interrupted(self) -> int:
        """Chỗ còn `pending` từ lần trước: không rõ đã gửi chưa, nên không gửi lại."""
        left = [key for key, row in self._rows().items() if row.status == "pending"]
        self._finish(left, "unknown", "chương trình dừng khi đang gửi")
        return len(left)

    def _finish(self, keys: list[NotificationKey], status: NotificationStatus, detail: str) -> None:
        for key in keys:
            self.repository.finish_notification(key, status, detail, at=self.clock.now())

    def _send(
        self, new: dict[NotificationKey, Alert], build: Callable[[str], Notifier]
    ) -> ChannelResult:
        try:
            notifier = build(self.name)
        except Exception as error:
            # Chưa giữ chỗ, nên sửa xong cấu hình là tin được gửi mà không mất lượt thử.
            return ChannelResult("failed", len(new), mask(str(error)))
        taken = [
            key
            for key in new
            if self.repository.reserve_notification(
                key, at=self.clock.now(), max_attempts=MAX_ATTEMPTS, retry_after=SLOW_RETRY
            )
        ]
        if not taken:
            return ChannelResult("idle")
        # Che trước khi soạn: soạn tin có cắt ngắn, mà bí mật bị cắt thì không còn nhận ra được.
        shown = [new[key].model_copy(update={"message": mask(new[key].message)}) for key in taken]
        message = compose(
            shown,
            texts={lang: self.locales.section(lang, "notify") for lang in LANGUAGES},
            disclaimers=_DISCLAIMERS,
        )
        status: Literal["sent", "failed", "unknown"] = "sent"
        detail = ""
        try:
            notifier.send(message)
        except NotSentError as error:
            status, detail = "failed", mask(str(error))
        except UnknownDeliveryError as error:
            status, detail = "unknown", mask(str(error))
        except Exception as error:
            # Lỗi ngoài dự kiến: có thể tin đã đi. Chỉ nêu loại lỗi vì nội dung có thể chứa bí mật.
            status, detail = "unknown", type(error).__name__
        self._finish(taken, status, detail)
        return ChannelResult(status, len(taken), detail)


def _can_send(row: NotificationRecord | None, now: datetime) -> bool:
    if row is None:
        return True
    return row.status == "failed" and (
        row.attempts < MAX_ATTEMPTS or now - row.updated_at >= SLOW_RETRY
    )
