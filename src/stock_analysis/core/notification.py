"""Thông báo đẩy: khóa chống trùng, chọn cảnh báo cần gửi, soạn tin và cổng kênh gửi (FR-019).

Hàm thuần: không đọc kho, không gọi mạng. Chuỗi hiển thị và tuyên bố miễn trừ do nơi gọi truyền vào.
"""

from collections.abc import Mapping, Sequence
from datetime import date
from typing import Any, Literal, Protocol
from zoneinfo import ZoneInfo

from pydantic import AwareDatetime, Field

from stock_analysis.core.errors import StockAnalysisError
from stock_analysis.core.models import Alert, AlertKind, Language, Model
from stock_analysis.core.severity import AlertSeverity, at_least, severity_of

# `pending`: đã giữ chỗ, chưa biết kết quả. `failed`: chắc chắn chưa gửi. `unknown`: không rõ.
NotificationStatus = Literal["pending", "sent", "failed", "unknown"]
# Giới hạn để tin luôn ngắn hơn 4.096 ký tự, mức tối đa của Telegram.
MAX_LISTED = 10
_MAX_SUBJECT = 40
_MAX_DETAIL = 120


class NotSentError(StockAnalysisError):
    """Tin chắc chắn chưa được gửi, nên được phép thử lại."""


class UnknownDeliveryError(StockAnalysisError):
    """Không rõ tin đã tới hay chưa, nên không gửi lại."""


class NotificationKey(Model):
    """Khóa chống trùng. `day` là ngày **mở** cảnh báo theo giờ Việt Nam."""

    day: date
    kind: AlertKind
    subject: str = Field(min_length=1)
    channel: str = Field(min_length=1)


class NotificationRecord(Model):
    """Một dòng nhật ký gửi."""

    key: NotificationKey
    status: NotificationStatus
    attempts: int = Field(ge=1)
    detail: str = ""
    created_at: AwareDatetime
    updated_at: AwareDatetime


class Message(Model):
    """Tin gửi đi: `title` một dòng, `body` là chữ thuần."""

    title: str = Field(min_length=1)
    body: str = Field(min_length=1)


class Notifier(Protocol):
    """Một kênh gửi. Đăng ký bằng `register_notifier`."""

    version: str

    def send(self, message: Message) -> None:
        """Gửi tin. Lỗi là `NotSentError` hoặc `UnknownDeliveryError`; nội dung lỗi không được chứa
        token, mật khẩu hay địa chỉ."""
        ...


def notification_key(alert: Alert, channel: str, *, timezone: str) -> NotificationKey:
    day = alert.first_seen_at.astimezone(ZoneInfo(timezone)).date()
    return NotificationKey(day=day, kind=alert.kind, subject=alert.subject, channel=channel)


def wanted(alerts: Sequence[Alert], minimum: AlertSeverity) -> list[Alert]:
    """Cảnh báo từ mức `minimum` trở lên, trừ `notify_failed`: gửi cảnh báo về kênh hỏng qua chính
    các kênh sẽ tự sinh thêm tin."""
    return [
        alert
        for alert in alerts
        if alert.kind != "notify_failed" and at_least(severity_of(alert.kind), minimum)
    ]


def _short(text: str, limit: int) -> str:
    line = " ".join(text.split())
    return line if len(line) <= limit else f"{line[: limit - 1]}…"


def compose(
    alerts: Sequence[Alert],
    *,
    texts: Mapping[Language, Mapping[str, Any]],
    disclaimers: Mapping[Language, str],
) -> Message:
    """Gom các cảnh báo thành một tin ngắn, đủ mọi ngôn ngữ của `texts`.

    `texts[lang]` là mục `notify` của file ngôn ngữ. Chi tiết của cảnh báo chỉ có tiếng Việt nên
    chỉ nằm ở phần tiếng Việt; phần ngôn ngữ khác nêu loại và đối tượng.
    """
    listed, more = alerts[:MAX_LISTED], len(alerts) - MAX_LISTED
    parts = []
    for lang, text in texts.items():
        lines = [text["intro"]]
        for alert in listed:
            line = f"- {text['kinds'][alert.kind]} ({_short(alert.subject, _MAX_SUBJECT)})"
            if lang == "vi":
                line += f": {_short(alert.message, _MAX_DETAIL)}"
            lines.append(line)
        if more > 0:
            lines.append(text["more"].format(count=more))
        parts.append("\n".join([*lines, disclaimers[lang]]))
    title = " | ".join(text["title"].format(count=len(alerts)) for text in texts.values())
    return Message(title=title, body="\n\n".join(parts))
