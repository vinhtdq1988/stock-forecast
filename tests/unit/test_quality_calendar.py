"""Quy tắc về ngày: thiếu, thừa, cũ, lệch giữa ba file, và lịch khác với VNINDEX."""

from datetime import date

from stock_analysis.core.calendar import TradingCalendar
from stock_analysis.core.quality import calendar as rules

# Tuần 24–28/06/2024, giả sử thứ Tư 26/06 là ngày nghỉ.
MONDAY, TUESDAY, HOLIDAY, THURSDAY, FRIDAY = (date(2024, 6, day) for day in range(24, 29))
SATURDAY = date(2024, 6, 29)
CALENDAR = TradingCalendar([HOLIDAY], valid_from=date(2024, 1, 1), valid_through=date(2024, 12, 31))


def found(issues: list) -> list[tuple[str, date, str, str]]:
    return [(i.symbol, i.date, i.rule, i.severity) for i in issues]


def test_a_trading_day_without_data_is_missing() -> None:
    issues = rules.missing_days("VCB", [MONDAY, THURSDAY, FRIDAY], CALENDAR)

    assert found(issues) == [("VCB", TUESDAY, "Q_MISSING_DAY", "WARN")]


def test_days_outside_the_data_or_the_calendar_are_not_called_missing() -> None:
    assert rules.missing_days("VCB", [THURSDAY], CALENDAR) == []
    assert rules.missing_days("VCB", [], CALENDAR) == []
    before = [date(2023, 12, 28), date(2024, 1, 2)]
    assert [i.date for i in rules.missing_days("VCB", before, CALENDAR)] == [date(2024, 1, 1)]


def test_data_on_a_closed_day_is_extra() -> None:
    days = [date(2023, 12, 30), MONDAY, HOLIDAY, SATURDAY]

    issues = rules.extra_days("VCB", days, CALENDAR)

    assert found(issues) == [
        ("VCB", HOLIDAY, "Q_EXTRA_DAY", "WARN"),
        ("VCB", SATURDAY, "Q_EXTRA_DAY", "WARN"),
    ]


def test_data_older_than_the_latest_session_is_stale() -> None:
    issues = rules.stale("VCB", [MONDAY, TUESDAY], latest_session=FRIDAY)

    assert found(issues) == [("VCB", TUESDAY, "Q_STALE", "WARN")]
    assert "2024-06-28" in issues[0].message
    assert rules.stale("VCB", [MONDAY, FRIDAY], latest_session=FRIDAY) == []
    assert rules.stale("VCB", [], latest_session=FRIDAY) == []


def test_a_day_missing_from_one_file_names_that_file() -> None:
    every = [MONDAY, TUESDAY, THURSDAY, FRIDAY]

    issues = rules.file_date_gaps(
        "VCB",
        raw=[MONDAY, THURSDAY, FRIDAY],
        adjusted=[MONDAY, TUESDAY, THURSDAY],
        index=every,
    )

    assert found(issues) == [
        ("VCB", TUESDAY, "Q_FILE_DATE_GAP", "WARN"),
        ("VCB", FRIDAY, "Q_FILE_DATE_GAP", "WARN"),
    ]
    assert [i.value for i in issues] == ["raw", "adjusted"]
    assert "giá gốc" in issues[0].message
    assert "điều chỉnh" in issues[1].message


def test_a_day_missing_from_two_files_names_both() -> None:
    issues = rules.file_date_gaps(
        "VCB", raw=[MONDAY, FRIDAY], adjusted=[MONDAY, FRIDAY], index=[MONDAY, TUESDAY, FRIDAY]
    )

    assert [(i.date, i.value) for i in issues] == [(TUESDAY, "raw,adjusted")]


def test_history_before_the_first_raw_bar_is_not_a_gap() -> None:
    issues = rules.file_date_gaps(
        "VCB", raw=[THURSDAY, FRIDAY], adjusted=[MONDAY, THURSDAY, FRIDAY], index=[TUESDAY, FRIDAY]
    )

    assert [(i.date, i.value) for i in issues] == [(THURSDAY, "index")]
    assert rules.file_date_gaps("VCB", raw=[], adjusted=[MONDAY], index=[MONDAY]) == []


def test_calendar_disagreeing_with_the_index_is_warned_about() -> None:
    # Thiếu thứ Ba, có thêm ngày lịch ghi là nghỉ, và ngày cũ hơn lịch thì bỏ qua.
    days = [date(2000, 7, 28), MONDAY, HOLIDAY, THURSDAY, FRIDAY]
    narrow = TradingCalendar([HOLIDAY], valid_from=MONDAY, valid_through=FRIDAY)

    issues = rules.index_vs_calendar("VNINDEX", days, narrow)

    assert found(issues) == [
        ("VNINDEX", TUESDAY, "Q_MISSING_DAY", "WARN"),
        ("VNINDEX", HOLIDAY, "Q_EXTRA_DAY", "WARN"),
    ]
