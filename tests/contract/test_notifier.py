"""Bộ test chung cho hai kênh gửi, bằng transport giả: không gọi mạng, không gửi tin thật."""

import json
import smtplib
import ssl
import traceback
from collections.abc import Callable
from email.message import EmailMessage
from typing import Any

import httpx
import pytest

from stock_analysis.adapters.notifier.email import EmailNotifier
from stock_analysis.adapters.notifier.telegram import TelegramNotifier
from stock_analysis.core.errors import ConfigError
from stock_analysis.core.notification import (
    Message,
    Notifier,
    NotSentError,
    UnknownDeliveryError,
)

TOKEN = "123456789:AAFakeTokenOnlyForTests-000000000000"
CHAT = "-1009876543210"
PASSWORD = "mat-khau-smtp-gia"
TELEGRAM_VALUES = {"TELEGRAM_BOT_TOKEN": TOKEN, "TELEGRAM_CHAT_ID": CHAT}
EMAIL_VALUES = {
    "SMTP_HOST": "smtp.vidu.test",
    "SMTP_PORT": "587",
    "SMTP_USER": "nguoi-gui",
    "SMTP_PASSWORD": PASSWORD,
    "ALERT_EMAIL_FROM": "bao@vidu.test",
    "ALERT_EMAIL_TO": "mot@vidu.test, hai@vidu.test",
}
SECRETS = (TOKEN, CHAT, PASSWORD, "bao@vidu.test", "mot@vidu.test")
MESSAGE = Message(title="1 cảnh báo", body="Phiên bị lỡ\nMissed session")


class FakeSmtp:
    """Máy chủ thư giả: ghi lại thứ tự lệnh, ném lỗi ở bước được chọn."""

    def __init__(self, fail_at: str = "", error: Exception | None = None) -> None:
        self.fail_at, self.error = fail_at, error
        self.calls: list[str] = []
        self.sent: list[EmailMessage] = []
        self.context: ssl.SSLContext | None = None

    def _step(self, name: str) -> None:
        self.calls.append(name)
        if name == self.fail_at and self.error is not None:
            raise self.error

    def connect(self, host: str, port: int, **options: Any) -> "FakeSmtp":
        self.context = options.get("context")
        self._step("connect")
        return self

    def starttls(self, *, context: ssl.SSLContext) -> None:
        self.context = context
        self._step("starttls")

    def login(self, user: str, password: str) -> None:
        self._step("login")

    def send_message(self, message: EmailMessage, **_: Any) -> dict[str, Any]:
        self._step("send")
        self.sent.append(message)
        return {}

    def quit(self) -> None:
        self._step("quit")

    def close(self) -> None:
        self.calls.append("close")


def telegram(handler: Callable[[httpx.Request], httpx.Response]) -> TelegramNotifier:
    return TelegramNotifier(TELEGRAM_VALUES, transport=httpx.MockTransport(handler))


def email(server: FakeSmtp, **changes: str) -> EmailNotifier:
    return EmailNotifier({**EMAIL_VALUES, **changes}, smtp=server.connect, smtp_ssl=server.connect)


def raising(error: Exception) -> Callable[[httpx.Request], httpx.Response]:
    def handler(request: httpx.Request) -> httpx.Response:
        raise error

    return handler


def test_telegram_sends_one_message_to_the_chat() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json={"ok": True})

    telegram(handler).send(MESSAGE)

    [request] = seen
    assert request.url.scheme == "https"
    assert request.url.path == f"/bot{TOKEN}/sendMessage"
    sent = json.loads(request.content)
    assert sent["chat_id"] == CHAT
    assert MESSAGE.title in sent["text"]
    assert MESSAGE.body in sent["text"]


def test_email_logs_in_and_sends_only_after_tls() -> None:
    server = FakeSmtp()

    email(server).send(MESSAGE)

    assert server.calls[:4] == ["connect", "starttls", "login", "send"]
    assert server.context is not None
    assert server.context.verify_mode == ssl.CERT_REQUIRED
    assert server.context.check_hostname
    [message] = server.sent
    assert message["Subject"] == MESSAGE.title
    assert message["To"] == "mot@vidu.test, hai@vidu.test"
    assert message.get_content().strip() == MESSAGE.body


def test_email_on_port_465_uses_tls_from_the_start() -> None:
    server = FakeSmtp()

    email(server, SMTP_PORT="465").send(MESSAGE)

    assert server.calls[:3] == ["connect", "login", "send"]
    assert server.context is not None


SURELY_NOT_SENT: list[tuple[str, Callable[[], Notifier]]] = [
    ("telegram-connect", lambda: telegram(raising(httpx.ConnectError(f"x {TOKEN}")))),
    ("telegram-connect-timeout", lambda: telegram(raising(httpx.ConnectTimeout(TOKEN)))),
    (
        "telegram-refused",
        lambda: telegram(lambda _: httpx.Response(401, text=f"sai {TOKEN} {CHAT}")),
    ),
    ("email-connect", lambda: email(FakeSmtp("connect", OSError(PASSWORD)))),
    ("email-connect-timeout", lambda: email(FakeSmtp("connect", TimeoutError(PASSWORD)))),
    ("email-no-tls", lambda: email(FakeSmtp("starttls", smtplib.SMTPNotSupportedError("x")))),
    (
        "email-login",
        lambda: email(
            FakeSmtp("login", smtplib.SMTPAuthenticationError(535, PASSWORD.encode("ascii")))
        ),
    ),
    (
        "email-refused",
        lambda: email(
            FakeSmtp("send", smtplib.SMTPRecipientsRefused({"mot@vidu.test": (550, b"x")}))
        ),
    ),
]
NOT_KNOWN: list[tuple[str, Callable[[], Notifier]]] = [
    ("telegram-timeout", lambda: telegram(raising(httpx.ReadTimeout(f"x {TOKEN}")))),
    ("telegram-cut", lambda: telegram(raising(httpx.RemoteProtocolError(TOKEN)))),
    ("telegram-server-error", lambda: telegram(lambda _: httpx.Response(502, text=TOKEN))),
    ("email-timeout", lambda: email(FakeSmtp("send", TimeoutError(PASSWORD)))),
    ("email-cut", lambda: email(FakeSmtp("send", smtplib.SMTPServerDisconnected(PASSWORD)))),
]


def check_error(make: Callable[[], Notifier], expected: type[Exception]) -> None:
    """Đúng loại lỗi, và cả vết lỗi đầy đủ cũng không có bí mật."""
    notifier = make()
    with pytest.raises(expected) as caught:
        notifier.send(MESSAGE)

    text = "".join(traceback.format_exception(caught.value))
    assert not [secret for secret in SECRETS if secret in text]


@pytest.mark.parametrize(
    "make", [m for _, m in SURELY_NOT_SENT], ids=[n for n, _ in SURELY_NOT_SENT]
)
def test_an_error_before_the_message_left_is_surely_not_sent(make: Callable[[], Notifier]) -> None:
    check_error(make, NotSentError)


@pytest.mark.parametrize("make", [m for _, m in NOT_KNOWN], ids=[n for n, _ in NOT_KNOWN])
def test_an_error_while_waiting_for_the_answer_is_unknown(make: Callable[[], Notifier]) -> None:
    check_error(make, UnknownDeliveryError)


def test_an_error_after_the_mail_was_accepted_is_still_a_success() -> None:
    server = FakeSmtp("quit", smtplib.SMTPServerDisconnected("đóng sớm"))

    email(server).send(MESSAGE)

    assert len(server.sent) == 1


def test_a_wrong_port_names_the_variable_without_its_value() -> None:
    with pytest.raises(ConfigError, match="SMTP_PORT") as caught:
        email(FakeSmtp(), SMTP_PORT="nam-tram")

    assert "nam-tram" not in str(caught.value)


@pytest.mark.parametrize("kind", [TelegramNotifier, EmailNotifier])
def test_each_channel_declares_its_variables_without_the_config_prefix(kind: Any) -> None:
    assert kind.version
    assert kind.VARIABLES
    assert not [name for name in kind.VARIABLES if name.startswith("SA_")]
