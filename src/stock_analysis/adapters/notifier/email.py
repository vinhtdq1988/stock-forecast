"""Kênh email qua SMTP, luôn dùng TLS và kiểm chứng chỉ máy chủ.

Cổng 465 dùng TLS ngay từ đầu; cổng khác thì bật TLS bằng `STARTTLS` trước khi đăng nhập. Câu trả
lời của máy chủ thư có thể chứa địa chỉ, nên lỗi chỉ nêu loại lỗi.
"""

import contextlib
import smtplib
import ssl
from collections.abc import Callable, Mapping
from email.message import EmailMessage
from typing import Any

from stock_analysis.core.errors import ConfigError
from stock_analysis.core.notification import Message, NotSentError, UnknownDeliveryError
from stock_analysis.registry import register_notifier

_TIMEOUT_SECONDS = 15.0
_TLS_FROM_THE_START = 465
# Máy chủ thư từ chối rõ ràng, hoặc tin không gửi được từ phía mình.
_REFUSED = (
    smtplib.SMTPRecipientsRefused,
    smtplib.SMTPSenderRefused,
    smtplib.SMTPDataError,
    smtplib.SMTPNotSupportedError,
    ValueError,
)


def _port(text: str) -> int:
    try:
        return int(text)
    except ValueError:
        raise ConfigError("Biến môi trường SMTP_PORT phải là số cổng") from None


@register_notifier("email")
class EmailNotifier:
    """Gửi một thư chữ thuần tới mọi địa chỉ trong `ALERT_EMAIL_TO` (cách nhau bằng dấu phẩy)."""

    version = "1"
    VARIABLES = (
        "SMTP_HOST",
        "SMTP_PORT",
        "SMTP_USER",
        "SMTP_PASSWORD",
        "ALERT_EMAIL_FROM",
        "ALERT_EMAIL_TO",
    )

    def __init__(
        self,
        values: Mapping[str, str],
        *,
        smtp: Callable[..., Any] = smtplib.SMTP,
        smtp_ssl: Callable[..., Any] = smtplib.SMTP_SSL,
    ) -> None:
        self._values = {name: values[name].strip() for name in self.VARIABLES}
        self._port = _port(self._values["SMTP_PORT"])
        self._smtp, self._smtp_ssl = smtp, smtp_ssl

    def send(self, message: Message) -> None:
        connection: Any = None
        try:
            try:
                connection = self._connect()
                self._secure_login(connection)
            except (smtplib.SMTPException, OSError, ValueError) as error:
                raise NotSentError(
                    f"Không kết nối hoặc đăng nhập được máy chủ thư ({type(error).__name__})"
                ) from None
            self._deliver(connection, message)
        finally:
            if connection is not None:
                # Thư đã được nhận hoặc đã báo lỗi; đóng kết nối lỗi không đổi kết quả.
                with contextlib.suppress(smtplib.SMTPException, OSError):
                    connection.quit()
                connection.close()

    def _connect(self) -> Any:
        host = self._values["SMTP_HOST"]
        if self._port == _TLS_FROM_THE_START:
            return self._smtp_ssl(
                host, self._port, timeout=_TIMEOUT_SECONDS, context=ssl.create_default_context()
            )
        return self._smtp(host, self._port, timeout=_TIMEOUT_SECONDS)

    def _secure_login(self, connection: Any) -> None:
        if self._port != _TLS_FROM_THE_START:
            connection.starttls(context=ssl.create_default_context())
        connection.login(self._values["SMTP_USER"], self._values["SMTP_PASSWORD"])

    def _deliver(self, connection: Any, message: Message) -> None:
        try:
            mail = EmailMessage()
            mail["Subject"] = message.title
            mail["From"] = self._values["ALERT_EMAIL_FROM"]
            mail["To"] = self._values["ALERT_EMAIL_TO"]
            mail.set_content(message.body)
            connection.send_message(mail)
        except _REFUSED as error:
            raise NotSentError(f"Máy chủ thư từ chối thư ({type(error).__name__})") from None
        except (smtplib.SMTPException, OSError) as error:
            raise UnknownDeliveryError(
                f"Mất kết nối khi đang gửi thư ({type(error).__name__}), không rõ thư đã gửi chưa"
            ) from None
