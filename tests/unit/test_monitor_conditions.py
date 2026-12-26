"""`find_conditions`: khi nào mỗi loại cảnh báo được phát (FR-011). Hàm thuần, không đọc CSDL."""

import uuid
from datetime import date, datetime, timedelta
from typing import Any

import pytest

from stock_analysis.config.schema import MonitoringConfig
from stock_analysis.core.calendar import TradingCalendar
from stock_analysis.core.models import RunRecord, RunStatus
from stock_analysis.pipeline.health import HealthReport, SessionHealth, SessionStatus
from stock_analysis.pipeline.monitor import (
    AUTO_CLOSE_KINDS,
    Condition,
    find_conditions,
    waiting_approvals,
)
from stock_analysis.pipeline.session_state import daily_message
from tests.helpers.clock import VIETNAM
from tests.helpers.learned import event, state
from tests.helpers.pipeline_world import ROOT

CALENDAR = TradingCalendar.from_yaml(ROOT / "config" / "holidays_vn.yaml")
THURSDAY, FRIDAY = date(2024, 6, 27), date(2024, 6, 28)
NOW = datetime(2024, 7, 1, 10, 0, tzinfo=VIETNAM)
RUN_ID = str(uuid.UUID(int=7))
VERSION = "abc123def456"


def session(
    day: date, status: SessionStatus = "complete", *, missed: bool = False
) -> SessionHealth:
    missing = {} if status == "complete" else {"VNM": "chưa có dự báo thật"}
    return SessionHealth(day, status, missed, VERSION, missing)


def health(*sessions: SessionHealth, latest_data: date | None = FRIDAY) -> HealthReport:
    start = sessions[0].session if sessions else None
    return HealthReport(None, latest_data, 0, start, list(sessions))


def row(
    step: str,
    day: date,
    status: RunStatus = "ok",
    *,
    at: datetime = NOW,
    message: str | None = None,
) -> RunRecord:
    return RunRecord(
        run_id=RUN_ID,
        step=step,
        target_session=day,
        trigger="auto",
        status=status,
        started_at=at,
        finished_at=at,
        message=message,
    )


def conditions(report: HealthReport, runs: list[RunRecord] | None = None, **changes: Any) -> Any:
    arguments: dict[str, Any] = {
        "health": report,
        "runs": runs or [],
        "now": NOW,
        "target": FRIDAY,
        "calendar": CALENDAR,
        "disk_percent": 10.0,
        "monitoring": MonitoringConfig(),
        "backup_max_age_hours": None,
    }
    return find_conditions(**{**arguments, **changes})


def keys(found: list[Condition]) -> set[tuple[str, str]]:
    return {(item.kind, item.subject) for item in found}


# --- pipeline_missed ---------------------------------------------------------------------------


def test_a_missed_session_gives_a_missed_condition_named_by_its_date() -> None:
    report = health(session(THURSDAY), session(FRIDAY, "failed", missed=True))

    found = conditions(report)

    assert keys(found) == {("pipeline_missed", "2024-06-28")}
    assert "2024-06-28" in found[0].message
    assert "VNM" in found[0].message


def test_every_missed_session_has_its_own_condition() -> None:
    report = health(
        session(THURSDAY, "failed", missed=True), session(FRIDAY, "failed", missed=True)
    )

    assert keys(conditions(report)) == {
        ("pipeline_missed", "2024-06-27"),
        ("pipeline_missed", "2024-06-28"),
    }


@pytest.mark.parametrize("status", ["complete", "waiting"])
def test_a_complete_or_still_waiting_session_is_not_a_problem(status: SessionStatus) -> None:
    assert conditions(health(session(FRIDAY, status))) == []


# --- pipeline_failed: phiên chưa đủ dự báo thật ------------------------------------------------


def test_a_session_with_runs_but_no_complete_forecasts_is_failed() -> None:
    report = health(session(FRIDAY, "failed"))
    runs = [row("daily", FRIDAY, "failed", message=daily_message(VERSION, "VNM: lỗi"))]

    assert keys(conditions(report, runs)) == {("pipeline_failed", "2024-06-28")}


def test_a_partly_done_session_past_its_deadline_is_failed() -> None:
    report = health(session(FRIDAY, "partial"))
    runs = [row("daily", FRIDAY, "failed")]

    assert keys(conditions(report, runs)) == {("pipeline_failed", "2024-06-28")}


def test_a_session_filled_in_by_a_rerun_is_not_failed_any_more() -> None:
    report = health(session(FRIDAY, "failed"))
    runs = [
        row("daily", FRIDAY, "failed", at=NOW - timedelta(hours=2)),
        row("daily", FRIDAY, "ok", at=NOW - timedelta(hours=1)),
    ]

    assert conditions(report, runs) == []


# --- pipeline_failed: bước phụ của phiên gần nhất ----------------------------------------------


@pytest.mark.parametrize("step", ["evaluate", "monitor", "learn", "report"])
def test_a_failed_post_step_of_the_latest_session_is_a_failed_condition(step: str) -> None:
    report = health(session(THURSDAY), session(FRIDAY))
    runs = [row("daily", FRIDAY), row(step, FRIDAY, "failed")]

    assert keys(conditions(report, runs)) == {("pipeline_failed", f"2024-06-28:{step}")}


def test_a_newer_ok_row_of_the_same_step_ends_the_condition() -> None:
    report = health(session(FRIDAY))
    runs = [
        row("learn", FRIDAY, "failed", at=NOW - timedelta(hours=2)),
        row("learn", FRIDAY, "ok", at=NOW - timedelta(hours=1)),
    ]

    assert conditions(report, runs) == []


def test_an_older_ok_row_does_not_hide_a_newer_failure() -> None:
    report = health(session(FRIDAY))
    runs = [
        row("learn", FRIDAY, "ok", at=NOW - timedelta(hours=2)),
        row("learn", FRIDAY, "failed", at=NOW - timedelta(hours=1)),
    ]

    assert keys(conditions(report, runs)) == {("pipeline_failed", "2024-06-28:learn")}


def test_a_failed_step_of_an_older_session_is_not_reported() -> None:
    report = health(session(THURSDAY), session(FRIDAY))

    assert conditions(report, [row("learn", THURSDAY, "failed")]) == []


def test_other_steps_failing_are_not_post_step_conditions() -> None:
    report = health(session(FRIDAY))

    assert conditions(report, [row("ingest", FRIDAY, "failed")]) == []


# --- data_stale --------------------------------------------------------------------------------


def test_data_exactly_at_the_threshold_is_not_stale() -> None:
    # Dữ liệu đến thứ Năm, phiên đích thứ Sáu: cách 1 phiên, ngưỡng 1.
    assert conditions(health(latest_data=THURSDAY)) == []


def test_data_beyond_the_threshold_is_stale() -> None:
    found = conditions(health(latest_data=date(2024, 6, 26)))

    assert keys(found) == {("data_stale", "data")}
    assert "2024-06-26" in found[0].message


def test_the_threshold_comes_from_the_config() -> None:
    strict = MonitoringConfig(data_stale_sessions=0)
    lenient = MonitoringConfig(data_stale_sessions=5)

    assert keys(conditions(health(latest_data=THURSDAY), monitoring=strict)) == {
        ("data_stale", "data")
    }
    assert conditions(health(latest_data=date(2024, 6, 24)), monitoring=lenient) == []


def test_no_data_at_all_is_stale() -> None:
    found = conditions(health(latest_data=None))

    assert keys(found) == {("data_stale", "data")}
    assert "chưa có dữ liệu" in found[0].message.lower()


def test_data_newer_than_the_target_is_never_stale() -> None:
    assert conditions(health(latest_data=date(2024, 7, 1))) == []


def test_a_weekend_does_not_count_as_stale_sessions() -> None:
    # Phiên đích thứ Hai, dữ liệu đến thứ Sáu: cách đúng 1 phiên.
    assert conditions(health(latest_data=FRIDAY), target=date(2024, 7, 1)) == []


# --- disk_high ---------------------------------------------------------------------------------


def test_a_disk_at_exactly_the_limit_is_fine_and_above_it_is_not() -> None:
    assert conditions(health(), disk_percent=80.0) == []

    found = conditions(health(), disk_percent=80.1)

    assert keys(found) == {("disk_high", "disk")}
    assert "80" in found[0].message


def test_the_disk_limit_comes_from_the_config() -> None:
    config = MonitoringConfig(disk_percent_max=50)

    assert keys(conditions(health(), disk_percent=60.0, monitoring=config)) == {
        ("disk_high", "disk")
    }
    assert conditions(health(), disk_percent=60.0) == []


# --- backup_failed -----------------------------------------------------------------------------


def backup(status: RunStatus, hours_ago: float, message: str | None = None) -> RunRecord:
    return row("backup", FRIDAY, status, at=NOW - timedelta(hours=hours_ago), message=message)


def test_a_failed_latest_backup_is_a_condition_with_the_reason() -> None:
    runs = [backup("ok", 30), backup("failed", 2, "restic: hết dung lượng")]

    found = conditions(health(), runs, backup_max_age_hours=36)

    assert keys(found) == {("backup_failed", "backup")}
    assert "hết dung lượng" in found[0].message


def test_no_ok_backup_within_the_max_age_is_a_condition() -> None:
    found = conditions(health(), [backup("ok", 40)], backup_max_age_hours=36)

    assert keys(found) == {("backup_failed", "backup")}
    assert "36" in found[0].message


def test_a_recent_ok_backup_is_fine() -> None:
    assert conditions(health(), [backup("ok", 35)], backup_max_age_hours=36) == []


def test_a_newer_ok_backup_ends_an_old_failure() -> None:
    runs = [backup("failed", 5), backup("ok", 1)]

    assert conditions(health(), runs, backup_max_age_hours=36) == []


def test_a_disabled_backup_never_raises_the_condition() -> None:
    runs = [backup("failed", 2), backup("ok", 100)]

    assert conditions(health(), runs, backup_max_age_hours=None) == []


def test_no_backup_row_yet_waits_until_the_max_age_has_passed_since_the_first_activity() -> None:
    young = [row("ingest", FRIDAY, at=NOW - timedelta(hours=5))]
    old = [row("ingest", FRIDAY, at=NOW - timedelta(hours=50))]

    assert conditions(health(), young, backup_max_age_hours=36) == []
    assert keys(conditions(health(), old, backup_max_age_hours=36)) == {("backup_failed", "backup")}


# --- approval_overdue (US6) --------------------------------------------------------------------


def test_a_candidate_waiting_longer_than_the_limit_is_reported_once() -> None:
    waiting = {"new": 5, "old": 6}

    found = conditions(health(), waiting_approvals=waiting, approval_limit=5)

    assert keys(found) == {("approval_overdue", "old")}
    assert "sa state approve old" in found[0].message
    assert conditions(health()) == []


def test_only_the_overdue_reminder_is_closed_by_the_monitor() -> None:
    assert "approval_overdue" in AUTO_CLOSE_KINDS
    # `refit_rejected` do bước `learn` mở và đóng; `monitor` không được đóng nhầm.
    assert "refit_rejected" not in AUTO_CLOSE_KINDS


def test_the_monitor_never_closes_the_alert_of_a_failed_challenger() -> None:
    # Phần chạy challenger tự mở và đóng cảnh báo này.
    assert "challenger_failed" not in AUTO_CLOSE_KINDS


def test_a_challenger_blocked_by_the_quality_gate_opens_no_alert() -> None:
    blocked = [row(f"challenger:{VERSION}", FRIDAY, "blocked")]

    assert conditions(health(), blocked) == []


def test_waiting_sessions_are_counted_from_the_creation_day() -> None:
    events = [event("a", "created", 0), event("b", "created", 0), event("b", "approved", 1)]

    # Tạo thứ Bảy 2024-06-01; đến hết thứ Sáu 2024-06-07 là năm phiên.
    now = datetime(2024, 6, 7, 22, tzinfo=VIETNAM)
    found = waiting_approvals([state("a"), state("b")], events, now=now, calendar=CALENDAR)

    assert found == {"a": 5}


def test_several_conditions_can_hold_at_once() -> None:
    report = health(session(FRIDAY, "failed", missed=True), latest_data=date(2024, 6, 20))

    found = conditions(report, disk_percent=95.0)

    assert keys(found) == {
        ("pipeline_missed", "2024-06-28"),
        ("data_stale", "data"),
        ("disk_high", "disk"),
    }
