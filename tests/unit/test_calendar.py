"""Lịch giao dịch: ngày nghỉ, đếm phiên, khoảng phủ."""

from datetime import date, timedelta
from pathlib import Path

import pytest

from stock_analysis.core.calendar import TradingCalendar
from stock_analysis.core.errors import CalendarRangeError, ConfigError

HOLIDAYS_FILE = Path(__file__).resolve().parents[2] / "config" / "holidays_vn.yaml"

HOLIDAYS_2027 = [
    date(2027, month, day)
    for month, day in (
        (1, 1),
        (2, 4),
        (2, 5),
        (2, 8),
        (2, 9),
        (2, 10),
        (4, 16),
        (4, 30),
        (5, 3),
        (7, 27),
        (9, 2),
        (9, 3),
        (11, 24),
    )
]


@pytest.fixture(scope="module")
def calendar() -> TradingCalendar:
    return TradingCalendar.from_yaml(HOLIDAYS_FILE)


@pytest.fixture
def small() -> TradingCalendar:
    """Hai tuần với một ngày nghỉ thứ Tư 08/05/2024."""
    return TradingCalendar(
        [date(2024, 5, 8)], valid_from=date(2024, 5, 6), valid_through=date(2024, 5, 17)
    )


@pytest.mark.parametrize(
    "day",
    [
        # Tết
        date(2019, 2, 4),
        date(2019, 2, 8),
        date(2020, 1, 23),
        date(2020, 1, 29),
        date(2024, 2, 8),
        date(2024, 2, 14),
        # 30/4 – 1/5
        date(2021, 4, 30),
        date(2021, 5, 3),
        date(2024, 4, 29),
        date(2024, 5, 1),
        # 2/9
        date(2022, 9, 1),
        date(2022, 9, 2),
        date(2026, 8, 31),
        date(2026, 9, 2),
        date(2026, 11, 24),
    ],
)
def test_known_holidays(calendar: TradingCalendar, day: date) -> None:
    assert not calendar.is_trading_day(day)


@pytest.mark.parametrize(
    "day", [date(2019, 2, 11), date(2024, 2, 7), date(2024, 2, 15), date(2024, 5, 2)]
)
def test_sessions_around_holidays(calendar: TradingCalendar, day: date) -> None:
    assert calendar.is_trading_day(day)


def test_2027_has_exactly_the_announced_holidays(calendar: TradingCalendar) -> None:
    weekdays = [
        day for offset in range(365) if (day := date(2027, 1, 1) + timedelta(offset)).weekday() < 5
    ]

    assert [day for day in weekdays if not calendar.is_trading_day(day)] == HOLIDAYS_2027


def test_exchange_halt_is_unscheduled(calendar: TradingCalendar) -> None:
    for day in (date(2018, 1, 23), date(2018, 1, 24)):
        assert not calendar.is_trading_day(day)
        assert calendar.is_unscheduled(day)
    assert not calendar.is_unscheduled(date(2018, 1, 1))


def test_covers_the_whole_data_range(calendar: TradingCalendar) -> None:
    assert calendar.valid_from <= date(2006, 1, 19)
    assert calendar.valid_through == date(2027, 12, 31)


def test_weekends_are_never_sessions(small: TradingCalendar) -> None:
    assert not small.is_trading_day(date(2024, 5, 11))
    assert not small.is_trading_day(date(2024, 5, 12))


def test_trading_days_includes_both_ends(small: TradingCalendar) -> None:
    days = small.trading_days(date(2024, 5, 7), date(2024, 5, 13))

    assert days == [date(2024, 5, d) for d in (7, 9, 10, 13)]
    assert small.trading_days(date(2024, 5, 11), date(2024, 5, 12)) == []


def test_previous_and_next_skip_the_given_day(small: TradingCalendar) -> None:
    assert small.next_trading_day(date(2024, 5, 7)) == date(2024, 5, 9)
    assert small.previous_trading_day(date(2024, 5, 13)) == date(2024, 5, 10)
    assert small.next_trading_day(date(2024, 5, 11)) == date(2024, 5, 13)


@pytest.mark.parametrize(
    ("start", "count", "expected"),
    [
        (date(2024, 5, 6), 5, date(2024, 5, 14)),
        (date(2024, 5, 14), -5, date(2024, 5, 6)),
        (date(2024, 5, 8), 1, date(2024, 5, 9)),
        (date(2024, 5, 7), 0, date(2024, 5, 7)),
    ],
)
def test_add_sessions_skips_weekends_and_holidays(
    small: TradingCalendar, start: date, count: int, expected: date
) -> None:
    assert small.add_sessions(start, count) == expected


def test_add_zero_sessions_to_a_holiday_is_an_error(small: TradingCalendar) -> None:
    with pytest.raises(ValueError, match="2024-05-08"):
        small.add_sessions(date(2024, 5, 8), 0)


@pytest.mark.parametrize("day", [date(2024, 5, 3), date(2024, 5, 20)])
def test_asking_outside_the_covered_range_is_an_error(small: TradingCalendar, day: date) -> None:
    with pytest.raises(CalendarRangeError, match=str(day)):
        small.is_trading_day(day)


def test_walking_past_the_end_is_an_error(small: TradingCalendar) -> None:
    with pytest.raises(CalendarRangeError, match="holidays_vn"):
        small.next_trading_day(date(2024, 5, 17))
    with pytest.raises(CalendarRangeError):
        small.add_sessions(date(2024, 5, 13), 10)


@pytest.mark.parametrize(
    "content",
    [
        "holidays: []\n",
        "valid_from: 2024-01-01\nvalid_through: 2023-01-01\nholidays: []\n",
        "valid_from: 2024-01-01\nvalid_through: 2024-12-31\nholidays: [sớm]\n",
        "valid_from: 2024-01-01\nvalid_through: 2024-12-31\nholidays: []\nsurprise: 1\n",
    ],
)
def test_bad_file_is_a_config_error(tmp_path: Path, content: str) -> None:
    path = tmp_path / "holidays.yaml"
    path.write_text(content, encoding="utf-8")

    with pytest.raises(ConfigError):
        TradingCalendar.from_yaml(path)
