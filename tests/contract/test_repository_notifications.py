"""Nhật ký gửi thông báo: giữ chỗ trước khi gửi, từ chối khóa trùng, thử lại có giới hạn."""

from collections.abc import Iterator
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest

from stock_analysis.adapters.storage.sqlite.repository import SqliteRepository
from stock_analysis.core.notification import NotificationKey, NotificationStatus

NOW = datetime.fromisoformat("2026-12-22T09:00:00+07:00")
KEY = NotificationKey(
    day=date(2026, 12, 22), kind="pipeline_missed", subject="2026-12-21", channel="telegram"
)

WAIT = timedelta(hours=3)


@pytest.fixture
def repository(tmp_path: Path) -> Iterator[SqliteRepository]:
    found = SqliteRepository(tmp_path / "db.sqlite")
    found.migrate()
    yield found
    found.close()


def test_a_place_is_kept_before_sending(repository: SqliteRepository) -> None:
    assert repository.reserve_notification(KEY, at=NOW, max_attempts=3, retry_after=WAIT)

    [row] = repository.list_notifications()
    assert (row.key, row.status, row.attempts) == (KEY, "pending", 1)


def test_the_same_key_is_refused(repository: SqliteRepository) -> None:
    repository.reserve_notification(KEY, at=NOW, max_attempts=3, retry_after=WAIT)

    assert not repository.reserve_notification(KEY, at=NOW, max_attempts=3, retry_after=WAIT)
    assert len(repository.list_notifications()) == 1


@pytest.mark.parametrize(
    "change",
    [
        {"day": date(2026, 12, 23)},
        {"kind": "data_stale"},
        {"subject": "2026-12-22"},
        {"channel": "email"},
    ],
)
def test_a_key_that_differs_in_one_part_is_another_notification(
    repository: SqliteRepository, change: dict[str, object]
) -> None:
    repository.reserve_notification(KEY, at=NOW, max_attempts=3, retry_after=WAIT)

    assert repository.reserve_notification(
        KEY.model_copy(update=change), at=NOW, max_attempts=3, retry_after=WAIT
    )
    assert len(repository.list_notifications()) == 2


def test_the_result_is_kept_with_the_kind_scope_day_and_channel(
    repository: SqliteRepository,
) -> None:
    repository.reserve_notification(KEY, at=NOW, max_attempts=3, retry_after=WAIT)
    repository.finish_notification(KEY, "sent", "", at=NOW + timedelta(seconds=2))

    [row] = repository.list_notifications()
    assert (row.key, row.status) == (KEY, "sent")
    assert (row.created_at, row.updated_at) == (NOW, NOW + timedelta(seconds=2))


@pytest.mark.parametrize("status", ["sent", "unknown"])
def test_a_sent_or_unknown_notification_is_never_sent_again(
    repository: SqliteRepository, status: NotificationStatus
) -> None:
    repository.reserve_notification(KEY, at=NOW, max_attempts=3, retry_after=WAIT)
    repository.finish_notification(KEY, status, "", at=NOW)

    assert not repository.reserve_notification(KEY, at=NOW, max_attempts=3, retry_after=WAIT)


def test_a_notification_surely_not_sent_can_be_retried_up_to_the_limit(
    repository: SqliteRepository,
) -> None:
    taken = []
    for _ in range(4):
        taken.append(repository.reserve_notification(KEY, at=NOW, max_attempts=3, retry_after=WAIT))
        if taken[-1]:
            repository.finish_notification(KEY, "failed", "không kết nối được", at=NOW)

    assert taken == [True, True, True, False]
    [row] = repository.list_notifications()
    assert (row.status, row.attempts, row.detail) == ("failed", 3, "không kết nối được")


def test_past_the_limit_a_retry_must_wait(repository: SqliteRepository) -> None:
    for _ in range(3):
        repository.reserve_notification(KEY, at=NOW, max_attempts=3, retry_after=WAIT)
        repository.finish_notification(KEY, "failed", "không kết nối được", at=NOW)

    early, late = NOW + WAIT - timedelta(minutes=1), NOW + WAIT
    assert not repository.reserve_notification(KEY, at=early, max_attempts=3, retry_after=WAIT)
    assert repository.reserve_notification(KEY, at=late, max_attempts=3, retry_after=WAIT)


def test_finishing_without_a_kept_place_is_an_error(repository: SqliteRepository) -> None:
    with pytest.raises(ValueError, match="giữ chỗ"):
        repository.finish_notification(KEY, "sent", "", at=NOW)
