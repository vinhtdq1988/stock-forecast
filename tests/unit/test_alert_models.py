"""Model cảnh báo: danh sách loại cố định, bất biến, cấm trường lạ."""

from datetime import UTC, datetime
from typing import Any, get_args

import pytest
from pydantic import ValidationError

from stock_analysis.core.models import Alert, AlertKind

NOW = datetime(2026, 12, 21, 10, tzinfo=UTC)


def alert(**changes: Any) -> Alert:
    values: dict[str, Any] = {
        "kind": "disk_high",
        "subject": "disk",
        "message": "Đĩa đã dùng 91%",
        "first_seen_at": NOW,
        "last_seen_at": NOW,
        **changes,
    }
    return Alert.model_validate(values)


def test_the_kinds_are_exactly_these() -> None:
    assert set(get_args(AlertKind)) == {
        "degradation",
        "degradation_warn",
        "challenger_failed",
        "training_failed",
        "notify_failed",
        "extra_data_missing",
        "refit_rejected",
        "approval_overdue",
        "data_revised",
        "drift",
        "safe_mode",
        "pipeline_failed",
        "pipeline_missed",
        "data_stale",
        "disk_high",
        "backup_failed",
        "quality_blocked",
        "source_fallback",
        "reconcile_failed",
    }


@pytest.mark.parametrize("kind", get_args(AlertKind))
def test_every_kind_is_accepted(kind: str) -> None:
    assert alert(kind=kind).kind == kind


def test_an_unknown_kind_is_rejected() -> None:
    with pytest.raises(ValidationError):
        alert(kind="cpu_high")


def test_a_new_alert_is_open_and_seen_once() -> None:
    found = alert()

    assert (found.status, found.occurrences, found.resolution, found.resolved_at) == (
        "open",
        1,
        None,
        None,
    )
    assert found.alert_id is None


def test_an_alert_is_immutable() -> None:
    found = alert()

    with pytest.raises(ValidationError):
        found.status = "resolved"


def test_an_unknown_field_is_rejected() -> None:
    with pytest.raises(ValidationError):
        alert(severity="high")


def test_the_subject_and_message_cannot_be_empty() -> None:
    with pytest.raises(ValidationError):
        alert(subject="")
    with pytest.raises(ValidationError):
        alert(message="")


def test_a_timestamp_needs_a_timezone() -> None:
    with pytest.raises(ValidationError):
        alert(first_seen_at=datetime.fromisoformat("2026-12-21T10:00:00"))


def test_the_resolution_is_auto_or_ack_only() -> None:
    assert alert(status="resolved", resolution="ack", resolved_at=NOW).resolution == "ack"
    with pytest.raises(ValidationError):
        alert(status="resolved", resolution="ignored", resolved_at=NOW)
