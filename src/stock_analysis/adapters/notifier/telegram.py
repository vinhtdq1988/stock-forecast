"""Kênh Telegram, dùng Bot API.

Địa chỉ gọi chứa token, nên lỗi của `httpx` không bao giờ được đưa ra ngoài: chỉ nêu loại lỗi hoặc
mã HTTP.
"""

import logging
from collections.abc import Mapping

import httpx

from stock_analysis.core.notification import Message, NotSentError, UnknownDeliveryError
from stock_analysis.registry import register_notifier

_API = "https://api.telegram.org"
_TIMEOUT_SECONDS = 10.0
# Lỗi xảy ra trước khi yêu cầu rời máy.
_BEFORE_SENDING = (
    httpx.ConnectError,
    httpx.ConnectTimeout,
    httpx.PoolTimeout,
    httpx.UnsupportedProtocol,
    httpx.InvalidURL,
)


class _HideRequestLines(logging.Filter):
    """Bỏ các dòng log mức thấp của `httpx`: chúng ghi cả địa chỉ, trong đó có token."""

    def filter(self, record: logging.LogRecord) -> bool:
        return record.levelno >= logging.WARNING


def _hide_request_lines() -> None:
    for name in ("httpx", "httpcore"):
        target = logging.getLogger(name)
        if not any(isinstance(item, _HideRequestLines) for item in target.filters):
            target.addFilter(_HideRequestLines())


@register_notifier("telegram")
class TelegramNotifier:
    """Gửi tin chữ thuần tới một cuộc trò chuyện."""

    version = "1"
    VARIABLES = ("TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID")

    def __init__(
        self, values: Mapping[str, str], *, transport: httpx.BaseTransport | None = None
    ) -> None:
        self._token = values["TELEGRAM_BOT_TOKEN"].strip()
        self._chat = values["TELEGRAM_CHAT_ID"].strip()
        self._transport = transport
        _hide_request_lines()

    def send(self, message: Message) -> None:
        status = self._post(f"{message.title}\n\n{message.body}")
        if status >= 500:
            raise UnknownDeliveryError(f"Telegram trả mã HTTP {status}, không rõ tin đã gửi chưa")
        if status != 200:
            raise NotSentError(f"Telegram từ chối tin (mã HTTP {status})")

    def _post(self, text: str) -> int:
        """Mã HTTP của phản hồi. `from None` để vết lỗi không kéo theo địa chỉ có token."""
        try:
            with httpx.Client(transport=self._transport, timeout=_TIMEOUT_SECONDS) as client:
                return client.post(
                    f"{_API}/bot{self._token}/sendMessage",
                    json={"chat_id": self._chat, "text": text, "disable_web_page_preview": True},
                ).status_code
        except _BEFORE_SENDING as error:
            raise NotSentError(f"Không kết nối được Telegram ({type(error).__name__})") from None
        except httpx.HTTPError as error:
            raise UnknownDeliveryError(
                f"Mất kết nối khi chờ Telegram ({type(error).__name__}), không rõ tin đã gửi chưa"
            ) from None
