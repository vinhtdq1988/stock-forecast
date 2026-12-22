"""Contract test: cảnh báo vận hành. Gom trùng bằng ràng buộc dữ liệu, có vòng đời mở và đóng."""

import sqlite3
from datetime import datetime, timedelta

import pytest

from stock_analysis.adapters.storage.sqlite.repository import SqliteRepository
from stock_analysis.core.errors import ConfigError
from stock_analysis.core.models import Alert
from stock_analysis.core.ports import AlertRepository
from tests.helpers.clock import VIETNAM

FIRST = datetime(2024, 6, 28, 22, 0, tzinfo=VIETNAM)


def later(minutes: int) -> datetime:
    return FIRST + timedelta(minutes=minutes)


def test_a_new_alert_is_stored_open_with_an_id(repository: AlertRepository) -> None:
    saved = repository.raise_alert("disk_high", "disk", "Đĩa đã dùng 91%", at=FIRST)

    assert saved.alert_id is not None
    assert (saved.kind, saved.subject, saved.status) == ("disk_high", "disk", "open")
    assert (saved.first_seen_at, saved.last_seen_at, saved.occurrences) == (FIRST, FIRST, 1)
    assert repository.list_alerts() == [saved]


def test_the_same_kind_and_subject_twice_is_one_open_row(repository: AlertRepository) -> None:
    first = repository.raise_alert("data_stale", "data", "Dữ liệu cũ 1 phiên", at=FIRST)

    again = repository.raise_alert("data_stale", "data", "Dữ liệu cũ 2 phiên", at=later(30))

    [only] = repository.list_alerts()
    assert only == again
    assert again.alert_id == first.alert_id
    assert again.occurrences == 2
    assert again.first_seen_at == FIRST
    assert again.last_seen_at == later(30)
    assert again.message == "Dữ liệu cũ 2 phiên"


def test_a_different_subject_is_a_separate_row(repository: AlertRepository) -> None:
    repository.raise_alert("pipeline_failed", "2024-06-27", "thiếu dự báo", at=FIRST)
    repository.raise_alert("pipeline_failed", "2024-06-28", "thiếu dự báo", at=FIRST)
    repository.raise_alert("pipeline_missed", "2024-06-28", "bị lỡ", at=FIRST)

    found = repository.list_alerts()

    assert [(a.kind, a.subject) for a in found] == [
        ("pipeline_failed", "2024-06-27"),
        ("pipeline_failed", "2024-06-28"),
        ("pipeline_missed", "2024-06-28"),
    ]


def test_resolving_closes_with_auto_and_leaves_other_alerts(repository: AlertRepository) -> None:
    repository.raise_alert("pipeline_failed", "2024-06-27", "thiếu", at=FIRST)
    repository.raise_alert("pipeline_failed", "2024-06-28", "thiếu", at=FIRST)
    repository.raise_alert("disk_high", "disk", "đầy", at=FIRST)

    closed = repository.resolve_alerts("pipeline_failed", ["2024-06-27"], at=later(5))

    assert [(a.subject, a.status, a.resolution, a.resolved_at) for a in closed] == [
        ("2024-06-27", "resolved", "auto", later(5))
    ]
    assert {(a.kind, a.subject) for a in repository.list_alerts()} == {
        ("pipeline_failed", "2024-06-28"),
        ("disk_high", "disk"),
    }


def test_resolving_without_subjects_closes_every_open_alert_of_the_kind(
    repository: AlertRepository,
) -> None:
    repository.raise_alert("pipeline_failed", "a", "x", at=FIRST)
    repository.raise_alert("pipeline_failed", "b", "x", at=FIRST)
    repository.raise_alert("disk_high", "disk", "x", at=FIRST)

    closed = repository.resolve_alerts("pipeline_failed", None, at=later(1))

    assert len(closed) == 2
    assert [a.kind for a in repository.list_alerts()] == ["disk_high"]


def test_resolving_what_is_not_open_changes_nothing(repository: AlertRepository) -> None:
    assert repository.resolve_alerts("disk_high", None, at=FIRST) == []
    repository.raise_alert("disk_high", "disk", "đầy", at=FIRST)

    assert repository.resolve_alerts("disk_high", ["other"], at=FIRST) == []
    assert len(repository.list_alerts()) == 1


def test_acknowledge_closes_with_ack(repository: AlertRepository) -> None:
    saved = repository.raise_alert("pipeline_missed", "2024-06-28", "bị lỡ", at=FIRST)
    assert saved.alert_id is not None

    closed = repository.acknowledge(saved.alert_id, at=later(10))

    assert (closed.status, closed.resolution, closed.resolved_at) == ("resolved", "ack", later(10))
    assert repository.list_alerts() == []


def test_acknowledging_an_unknown_id_is_an_error(repository: AlertRepository) -> None:
    with pytest.raises(ConfigError, match="999"):
        repository.acknowledge(999, at=FIRST)


def test_acknowledging_twice_is_an_error(repository: AlertRepository) -> None:
    saved = repository.raise_alert("pipeline_missed", "2024-06-28", "bị lỡ", at=FIRST)
    assert saved.alert_id is not None
    repository.acknowledge(saved.alert_id, at=later(1))

    with pytest.raises(ConfigError, match="đã đóng"):
        repository.acknowledge(saved.alert_id, at=later(2))


def test_the_same_condition_after_closing_opens_a_new_row(repository: AlertRepository) -> None:
    old = repository.raise_alert("disk_high", "disk", "đầy", at=FIRST)
    repository.resolve_alerts("disk_high", None, at=later(60))

    new = repository.raise_alert("disk_high", "disk", "lại đầy", at=later(120))

    assert new.alert_id != old.alert_id
    assert (new.occurrences, new.first_seen_at) == (1, later(120))
    everything = repository.list_alerts(include_resolved=True)
    assert [(a.alert_id, a.status) for a in everything] == [
        (old.alert_id, "resolved"),
        (new.alert_id, "open"),
    ]


def test_by_default_only_open_alerts_are_listed(repository: AlertRepository) -> None:
    repository.raise_alert("disk_high", "disk", "đầy", at=FIRST)
    repository.raise_alert("data_stale", "data", "cũ", at=FIRST)
    repository.resolve_alerts("data_stale", None, at=later(1))

    assert [a.kind for a in repository.list_alerts()] == ["disk_high"]
    assert [a.kind for a in repository.list_alerts(include_resolved=True)] == [
        "disk_high",
        "data_stale",
    ]


def test_two_open_rows_of_one_condition_cannot_exist(repository: SqliteRepository) -> None:
    """Ràng buộc nằm ở cơ sở dữ liệu: chèn thẳng dòng thứ hai bị từ chối."""
    repository.raise_alert("disk_high", "disk", "đầy", at=FIRST)
    connection = repository.connection

    with pytest.raises(sqlite3.IntegrityError, match="UNIQUE"):
        connection.execute(
            "INSERT INTO alerts (kind, subject, message, first_seen_at, last_seen_at, "
            "occurrences, status) VALUES ('disk_high', 'disk', 'x', ?, ?, 1, 'open')",
            (FIRST.isoformat(), FIRST.isoformat()),
        )


def test_a_saved_alert_round_trips_as_the_model(repository: AlertRepository) -> None:
    saved = repository.raise_alert(
        "backup_failed", "backup", "Sao lưu lỗi: hết dung lượng", at=FIRST
    )

    assert isinstance(saved, Alert)
    assert repository.list_alerts()[0] == saved
