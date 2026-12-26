"""Luồng gửi thông báo: tắt mặc định, không gửi trùng, kênh lỗi không làm hỏng việc khác (US6)."""

import logging
from collections.abc import Iterator
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from stock_analysis.adapters.storage.sqlite.repository import SqliteRepository
from stock_analysis.config.schema import PushConfig
from stock_analysis.core.models import AlertKind
from stock_analysis.core.notification import (
    Message,
    Notifier,
    NotSentError,
    UnknownDeliveryError,
    notification_key,
)
from stock_analysis.logging_setup import clear_secret_values, register_secret_value
from stock_analysis.pipeline.notify import MAX_ATTEMPTS, SLOW_RETRY, NotifyResult, run_notify
from stock_analysis.reporting.locales import load_locales
from tests.helpers.clock import FakeClock

NOW = datetime.fromisoformat("2026-12-22T09:00:00+07:00")
SECRET = "bi-mat-cua-kenh-gui"


class FakeChannel:
    """Kênh giả: giữ các tin nhận được, hoặc ném lỗi đã chọn."""

    id, version = "fake", "1"

    def __init__(self) -> None:
        self.error: Exception | None = None
        self.tries = 0
        self.messages: list[Message] = []

    def send(self, message: Message) -> None:
        self.tries += 1
        if self.error is not None:
            raise self.error
        self.messages.append(message)


class Desk:
    """Kho tạm, đồng hồ giả và hai kênh giả."""

    def __init__(self, repository: SqliteRepository) -> None:
        self.repository = repository
        self.clock = FakeClock(NOW)
        self.telegram, self.email = FakeChannel(), FakeChannel()
        self.built: list[str] = []

    def push(self, **changes: Any) -> PushConfig:
        values = {"enabled": True, "telegram": {"enabled": True}, "email": {"enabled": True}}
        return PushConfig.model_validate({**values, **changes})

    def run(self, **changes: Any) -> NotifyResult:
        def build(name: str) -> Notifier:
            self.built.append(name)
            return self.telegram if name == "telegram" else self.email

        return run_notify(
            repository=self.repository,
            push=self.push(**changes),
            build=build,
            clock=self.clock,
            timezone="Asia/Ho_Chi_Minh",
            locales=load_locales(),
        )

    def open(self, kind: AlertKind = "pipeline_missed", subject: str = "2026-12-21") -> None:
        self.repository.raise_alert(
            kind, subject, f"chi tiết {kind} {subject}", at=self.clock.now()
        )

    def failures(self) -> list[str]:
        return [a.subject for a in self.repository.list_alerts() if a.kind == "notify_failed"]

    def statuses(self, channel: str) -> list[str]:
        return [
            row.status for row in self.repository.list_notifications() if row.key.channel == channel
        ]


@pytest.fixture
def desk(tmp_path: Path) -> Iterator[Desk]:
    repository = SqliteRepository(tmp_path / "db.sqlite")
    repository.migrate()
    yield Desk(repository)
    repository.close()
    clear_secret_values()


@pytest.mark.parametrize(
    "changes",
    [{"enabled": False}, {"telegram": {"enabled": False}, "email": {"enabled": False}}],
)
def test_nothing_is_sent_or_built_while_push_is_off(desk: Desk, changes: dict[str, Any]) -> None:
    desk.open()

    desk.run(**changes)

    assert desk.built == []
    assert desk.repository.list_notifications() == []


def test_one_message_per_channel_groups_every_alert(desk: Desk) -> None:
    desk.open()
    desk.open("data_stale", "data")

    result = desk.run()

    for channel in (desk.telegram, desk.email):
        [message] = channel.messages
        assert "chi tiết pipeline_missed" in message.body
        assert "chi tiết data_stale" in message.body
    assert desk.statuses("telegram") == ["sent", "sent"]
    assert result.ok


def test_running_again_the_same_day_sends_nothing_more(desk: Desk) -> None:
    desk.open()
    desk.run()
    desk.run()

    assert desk.telegram.tries == desk.email.tries == 1


def test_an_alert_still_open_the_next_day_is_not_sent_again(desk: Desk) -> None:
    desk.open()
    desk.run()
    desk.clock.set(NOW + timedelta(days=1))
    desk.open()
    desk.run()

    assert desk.telegram.tries == 1


def test_an_alert_closed_and_opened_again_the_same_day_is_not_sent_again(desk: Desk) -> None:
    desk.open()
    desk.run()
    desk.repository.resolve_alerts("pipeline_missed", None, at=NOW)
    desk.clock.set(NOW + timedelta(hours=1))
    desk.open()
    desk.run()

    assert desk.telegram.tries == 1


def test_only_telegram_on_means_no_email(desk: Desk) -> None:
    desk.open()

    desk.run(email={"enabled": False})

    assert (desk.telegram.tries, desk.email.tries) == (1, 0)
    assert desk.built == ["telegram"]


def test_warn_and_info_are_not_sent_by_default(desk: Desk) -> None:
    desk.open("drift", "x")
    desk.open("extra_data_missing", "y")

    desk.run()

    assert desk.telegram.tries == 0


def test_a_broken_channel_opens_notify_failed_and_the_other_still_sends(desk: Desk) -> None:
    desk.open()
    desk.telegram.error = NotSentError("không kết nối được")

    result = desk.run()

    assert not result.ok
    assert desk.failures() == ["telegram"]
    assert desk.email.tries == 1
    assert desk.statuses("telegram") == ["failed"]


def test_a_message_surely_not_sent_is_retried_a_few_times_at_once(desk: Desk) -> None:
    desk.open()
    desk.telegram.error = NotSentError("không kết nối được")

    for _ in range(MAX_ATTEMPTS + 3):
        desk.run()

    assert desk.telegram.tries == MAX_ATTEMPTS
    assert desk.failures() == ["telegram"]


def test_an_alert_is_still_sent_after_a_long_outage(desk: Desk) -> None:
    desk.open()
    desk.telegram.error = NotSentError("không kết nối được")
    for _ in range(48):  # mất mạng một ngày, mỗi chu kỳ 30 phút
        desk.run()
        desk.clock.set(desk.clock.now() + timedelta(minutes=30))
    # Năm lần đầu liền nhau, sau đó ba giờ một lần.
    assert desk.telegram.tries == MAX_ATTEMPTS + 7
    desk.telegram.error = None

    desk.clock.set(desk.clock.now() + SLOW_RETRY)
    desk.run()
    desk.run()

    assert len(desk.telegram.messages) == 1
    assert desk.statuses("telegram") == ["sent"]
    assert desk.failures() == []


def test_a_retry_that_works_closes_notify_failed(desk: Desk) -> None:
    desk.open()
    desk.telegram.error = NotSentError("không kết nối được")
    desk.run()
    desk.telegram.error = None

    desk.run()

    assert desk.statuses("telegram") == ["sent"]
    assert desk.failures() == []


def test_a_timeout_is_unknown_and_never_sent_again(desk: Desk) -> None:
    desk.open()
    desk.telegram.error = UnknownDeliveryError("hết giờ chờ")
    desk.run()
    desk.telegram.error = None

    desk.run()

    assert desk.telegram.tries == 1
    assert desk.statuses("telegram") == ["unknown"]
    assert desk.failures() == ["telegram"]


def test_a_program_stopped_while_sending_leaves_an_unknown_not_a_second_message(
    desk: Desk,
) -> None:
    desk.open()
    [alert] = desk.repository.list_alerts()
    key = notification_key(alert, "telegram", timezone="Asia/Ho_Chi_Minh")
    desk.repository.reserve_notification(
        key, at=NOW, max_attempts=MAX_ATTEMPTS, retry_after=SLOW_RETRY
    )

    desk.run()

    assert desk.telegram.tries == 0
    assert desk.statuses("telegram") == ["unknown"]
    assert desk.failures() == ["telegram"]


def test_another_success_does_not_hide_an_alert_that_may_not_have_arrived(desk: Desk) -> None:
    desk.open()
    desk.telegram.error = UnknownDeliveryError("hết giờ chờ")
    desk.run()
    desk.telegram.error = None
    desk.open("data_stale", "data")

    desk.run()

    assert desk.telegram.tries == 2
    assert desk.failures() == ["telegram"]


def test_a_channel_that_cannot_be_built_keeps_the_alert_for_later(desk: Desk) -> None:
    desk.open()

    def build(name: str) -> Notifier:
        raise RuntimeError(f"thiếu biến {name}")

    result = run_notify(
        repository=desk.repository,
        push=desk.push(),
        build=build,
        clock=desk.clock,
        timezone="Asia/Ho_Chi_Minh",
        locales=load_locales(),
    )

    assert not result.ok
    assert desk.failures() == ["telegram", "email"]
    assert desk.repository.list_notifications() == []
    assert desk.run().ok


def test_no_secret_reaches_the_log_the_database_or_the_message(
    desk: Desk, caplog: pytest.LogCaptureFixture
) -> None:
    register_secret_value(SECRET)
    desk.repository.raise_alert("backup_failed", "backup", f"lỗi với {SECRET}", at=NOW)
    desk.telegram.error = RuntimeError(f"hỏng ở {SECRET}")

    with caplog.at_level(logging.DEBUG):
        result = desk.run()

    [message] = desk.email.messages
    stored = [row.model_dump_json() for row in desk.repository.list_notifications()]
    stored += [
        alert.message for alert in desk.repository.list_alerts() if alert.kind == "notify_failed"
    ]
    assert SECRET not in message.body
    assert SECRET not in " ".join(stored)
    assert SECRET not in caplog.text
    assert SECRET not in result.summary
