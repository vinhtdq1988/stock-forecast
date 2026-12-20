"""Mã nào đủ điều kiện phân tích (`data-model.md`, mục `data_quality_issues`)."""

from datetime import date, datetime, timedelta
from typing import Any

import pandas as pd

from stock_analysis.core.models import Instrument
from stock_analysis.core.quality.eligibility import StepRun, skip_reasons
from tests.helpers.clock import VIETNAM

START = date(2024, 1, 1)
DAYS = [day.date() for day in pd.bdate_range("2024-06-03", "2024-06-28")]
INGESTED = datetime(2024, 6, 28, 21, 45, tzinfo=VIETNAM)
LATER = INGESTED + timedelta(minutes=5)


def reasons(**changes: Any) -> tuple[str, ...]:
    values: dict[str, Any] = {
        "instrument": Instrument(symbol="VCB", exchange="HOSE", sector="bank"),
        "price_dates": DAYS,
        "as_of": date(2024, 6, 28),
        "min_history_sessions": 10,
        "history_start": START,
        "last_ingest": INGESTED,
        "last_quality": StepRun(at=LATER, actions_hash="h1"),
        "last_adjust": StepRun(at=LATER, actions_hash="h1"),
        "actions_hash": "h1",
        **changes,
    }
    return skip_reasons(**values)


def test_a_checked_symbol_with_enough_history_is_analysed() -> None:
    assert reasons() == ()
    # Không có lần nạp nào ghi lại thì không có gì mới hơn lần kiểm tra.
    assert reasons(last_ingest=None) == ()
    # Cùng thời điểm (đồng hồ đứng yên) không phải là “cũ hơn”.
    assert reasons(last_quality=StepRun(INGESTED, "h1"), last_adjust=StepRun(INGESTED, "h1")) == ()


def test_not_enough_history() -> None:
    (reason,) = reasons(min_history_sessions=len(DAYS) + 1)

    assert "lịch sử" in reason
    # Phiên trước history_start và sau ngày phân tích không được đếm.
    assert reasons(history_start=date(2024, 6, 20), min_history_sessions=10) != ()
    assert reasons(as_of=date(2024, 6, 10), min_history_sessions=10) != ()


def test_suspended_from_only_blocks_that_day_and_later() -> None:
    instrument = Instrument(
        symbol="VCB", exchange="HOSE", sector="bank", suspended_from=date(2024, 6, 20)
    )

    assert reasons(instrument=instrument, as_of=date(2024, 6, 19)) == ()
    (reason,) = reasons(instrument=instrument, as_of=date(2024, 6, 20))
    assert "tạm ngừng" in reason
    assert reasons(instrument=instrument) != ()


def test_no_price_on_the_analysis_day() -> None:
    (reason,) = reasons(price_dates=DAYS[:-1])

    assert "không có giá" in reason


def test_invalid_prices_do_not_block() -> None:
    # Điều kiện chỉ xét ngày có giá, nên lỗi bốn mức giá không thể chặn.
    assert reasons(price_dates=DAYS) == ()


def test_data_loaded_after_the_last_check_is_skipped_with_the_command_to_run() -> None:
    older = StepRun(at=INGESTED - timedelta(minutes=1), actions_hash="h1")

    for changes in ({"last_quality": older}, {"last_quality": None}):
        (reason,) = reasons(**changes)
        assert "sa quality" in reason
    for changes in ({"last_adjust": older}, {"last_adjust": None}):
        (reason,) = reasons(**changes)
        assert "sa adjust" in reason


def test_changed_actions_are_skipped_the_same_way() -> None:
    (quality,) = reasons(last_quality=StepRun(LATER, "old"))
    (adjust,) = reasons(last_adjust=StepRun(LATER, "old"))

    assert "sa quality" in quality
    assert "sa adjust" in adjust
    assert len(reasons(actions_hash="h2")) == 2


def test_a_permanent_reason_hides_the_reminder_to_run_the_checks() -> None:
    (reason,) = reasons(min_history_sessions=1000, last_quality=None, last_adjust=None)

    assert "lịch sử" in reason
