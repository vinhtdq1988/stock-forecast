"""Khi nào một dự báo được coi là dự báo thật (F2.03 bước 4)."""

from datetime import UTC, date, datetime, time, timedelta

import pytest

from stock_analysis.core.calendar import TradingCalendar
from stock_analysis.core.live import is_live_eligible
from tests.helpers.clock import VIETNAM
from tests.helpers.pipeline_world import ROOT

CALENDAR = TradingCalendar.from_yaml(ROOT / "config" / "holidays_vn.yaml")
MONDAY = date(2024, 6, 24)


def live(as_of: date, created_at: datetime, data_cutoff: date | None = None) -> bool:
    return is_live_eligible(
        as_of=as_of,
        created_at=created_at,
        data_cutoff=data_cutoff or as_of,
        calendar=CALENDAR,
        open_time=time(9, 0),
        timezone="Asia/Ho_Chi_Minh",
    )


def at(day: date, hour: int, minute: int = 0) -> datetime:
    return datetime.combine(day, time(hour, minute), VIETNAM)


@pytest.mark.parametrize(
    ("hour", "minute", "expected"), [(7, 0, True), (8, 59, True), (9, 0, False), (10, 0, False)]
)
def test_the_deadline_is_the_opening_of_the_next_session(
    hour: int, minute: int, expected: bool
) -> None:
    assert live(MONDAY, at(MONDAY + timedelta(days=1), hour, minute)) is expected


def test_the_same_evening_is_in_time() -> None:
    assert live(MONDAY, at(MONDAY, 21, 45))


def test_data_after_the_forecast_day_is_never_live() -> None:
    assert not live(MONDAY, at(MONDAY, 22), data_cutoff=MONDAY + timedelta(days=1))


@pytest.mark.parametrize(
    ("as_of", "next_session"),
    [
        (date(2024, 6, 28), date(2024, 7, 1)),  # cuối tuần
        (date(2024, 4, 26), date(2024, 5, 2)),  # nghỉ lễ 29/4 đến 01/5
    ],
)
def test_weekends_and_holidays_extend_the_deadline(as_of: date, next_session: date) -> None:
    assert live(as_of, at(next_session, 8, 59))
    assert not live(as_of, at(next_session, 9, 0))


def test_the_creation_time_may_use_another_timezone() -> None:
    # 01:59 UTC ngày thứ Ba là 08:59 giờ Việt Nam; 02:00 UTC là 09:00.
    assert live(MONDAY, datetime(2024, 6, 25, 1, 59, tzinfo=UTC))
    assert not live(MONDAY, datetime(2024, 6, 25, 2, 0, tzinfo=UTC))
