"""Tỷ lệ phiên chạy thành công: ba nhóm, mẫu số gồm cả phiên bị lỡ (US6, tiêu chí 8)."""

from datetime import date, datetime, time

import pytest

from stock_analysis.core.models import RunRecord, RunStatus
from stock_analysis.pipeline.success_rate import SuccessRate, success_rate
from tests.helpers.clock import VIETNAM

THURSDAY, FRIDAY, MONDAY = date(2024, 6, 27), date(2024, 6, 28), date(2024, 7, 1)


def daily(session: date, status: RunStatus, hour: int, *, symbol: str = "*") -> RunRecord:
    at = datetime.combine(session, time(hour), VIETNAM)
    return RunRecord(
        run_id=f"00000000-0000-4000-8000-0000000000{hour:02d}",
        step="daily",
        symbol=symbol,
        target_session=session,
        trigger="auto",
        status=status,
        started_at=at,
        finished_at=at,
    )


def test_each_session_belongs_to_exactly_one_group() -> None:
    runs = [
        daily(THURSDAY, "ok", 22),
        daily(FRIDAY, "failed", 21),
        daily(FRIDAY, "ok", 22),
    ]

    # Thứ Hai không có lần chạy nào: bị lỡ, vẫn nằm trong mẫu số.
    found = success_rate({THURSDAY: True, FRIDAY: True, MONDAY: False}, runs)

    assert found == SuccessRate(first_try=1, after_retry=1, failed=1)
    assert found.total == 3
    assert found.rate == pytest.approx(2 / 3)


def test_waiting_for_the_source_is_not_a_failed_try() -> None:
    runs = [daily(FRIDAY, "waiting", 21), daily(FRIDAY, "waiting", 22), daily(FRIDAY, "ok", 23)]

    assert success_rate({FRIDAY: True}, runs) == SuccessRate(first_try=1)


def test_a_failure_after_the_success_does_not_make_it_a_retry() -> None:
    runs = [daily(FRIDAY, "ok", 21), daily(FRIDAY, "failed", 23)]

    assert success_rate({FRIDAY: True}, runs) == SuccessRate(first_try=1)


def test_a_session_that_never_finished_failed_whatever_was_logged() -> None:
    assert success_rate({FRIDAY: False}, [daily(FRIDAY, "ok", 22)]) == SuccessRate(failed=1)


def test_only_the_total_row_of_the_same_session_counts() -> None:
    runs = [
        daily(THURSDAY, "failed", 21),
        daily(FRIDAY, "failed", 20, symbol="VCB"),
        daily(FRIDAY, "failed", 21).model_copy(update={"step": "report"}),
        daily(FRIDAY, "ok", 22),
    ]

    assert success_rate({FRIDAY: True}, runs) == SuccessRate(first_try=1)


def test_without_any_session_there_is_no_rate() -> None:
    found = success_rate({}, [])

    assert found.total == 0
    assert found.rate is None
