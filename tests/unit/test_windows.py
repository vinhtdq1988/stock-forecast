"""Cửa sổ kiểm tra: tính từ cấu hình, trạng thái, và chọn theo `--from`, `--to`."""

from datetime import date
from pathlib import Path

import pytest

from stock_analysis.backtest.windows import EvaluationWindow, evaluation_windows, select_windows
from stock_analysis.config.schema import TestWindowsConfig as WindowSettings
from stock_analysis.core.calendar import TradingCalendar
from stock_analysis.core.errors import ConfigError

ROOT = Path(__file__).resolve().parents[2]
CALENDAR = TradingCalendar.from_yaml(ROOT / "config" / "holidays_vn.yaml")
DEFAULT = WindowSettings(
    first=date(2017, 1, 1),
    last=date(2026, 12, 31),
    length_months=6,
    locked_from=date(2025, 1, 1),
)


def windows(**changes: object) -> list[EvaluationWindow]:
    return evaluation_windows(DEFAULT, calendar=CALENDAR, **changes)  # type: ignore[arg-type]  # **dict có kiểu rộng


def test_the_default_gives_sixteen_reusable_and_four_locked_windows() -> None:
    found = windows()

    assert [w.window_id for w in found] == [
        f"{year}H{half}" for year in range(2017, 2027) for half in (1, 2)
    ]
    assert [w.status for w in found] == ["reusable"] * 16 + ["locked"] * 4
    assert (found[0].start, found[0].end) == (date(2017, 1, 1), date(2017, 6, 30))
    assert (found[-1].start, found[-1].end) == (date(2026, 7, 1), date(2026, 12, 31))


def test_windows_follow_each_other_without_overlap() -> None:
    found = windows()

    for earlier, later in zip(found, found[1:], strict=False):
        assert (later.start - earlier.end).days == 1


def test_sessions_are_counted_on_the_trading_calendar() -> None:
    [first, *_] = windows()

    assert first.actual_sessions == len(CALENDAR.trading_days(first.start, first.end))


def test_a_window_short_of_data_records_its_real_length() -> None:
    last = windows(data_until=date(2026, 12, 18))[-1]

    assert last.end == date(2026, 12, 31)
    assert last.actual_sessions == len(CALENDAR.trading_days(last.start, date(2026, 12, 18)))
    assert windows(data_until=date(2026, 6, 30))[-1].actual_sessions == 0


def test_the_last_window_stops_at_the_configured_end() -> None:
    settings = DEFAULT.model_copy(update={"last": date(2026, 9, 15)})

    found = evaluation_windows(settings, calendar=CALENDAR)

    assert (found[-1].window_id, found[-1].end) == ("2026H2", date(2026, 9, 15))


def test_an_opened_window_is_consumed() -> None:
    found = {w.window_id: w.status for w in windows(opened=["2025H1"])}

    assert (found["2025H1"], found["2025H2"]) == ("consumed", "locked")


@pytest.mark.parametrize(
    ("months", "first_id", "second_id"),
    [(3, "2017Q1", "2017Q2"), (12, "2017", "2018"), (1, "2017-01", "2017-02")],
)
def test_other_lengths_have_readable_ids(months: int, first_id: str, second_id: str) -> None:
    settings = DEFAULT.model_copy(update={"length_months": months})

    found = evaluation_windows(settings, calendar=CALENDAR)

    assert [found[0].window_id, found[1].window_id] == [first_id, second_id]


def ids(found: list[EvaluationWindow]) -> list[str]:
    return [w.window_id for w in found]


def test_without_bounds_every_unlocked_window_is_chosen() -> None:
    found = windows(opened=["2025H1"])

    assert ids(select_windows(found)) == ids(found[:17])


def test_bounds_on_window_edges_are_accepted() -> None:
    chosen = select_windows(windows(), start=date(2018, 1, 1), end=date(2018, 12, 31))

    assert ids(chosen) == ["2018H1", "2018H2"]


def test_one_bound_alone_is_enough() -> None:
    found = windows()

    assert ids(select_windows(found, start=date(2024, 7, 1))) == ["2024H2"]
    assert ids(select_windows(found, end=date(2017, 6, 30))) == ["2017H1"]


@pytest.mark.parametrize(
    ("start", "end"),
    [
        (date(2018, 2, 1), None),
        (None, date(2018, 3, 31)),
        (date(2018, 1, 1), date(2018, 2, 28)),
        (date(2024, 1, 1), date(2025, 6, 30)),
        (date(2025, 1, 1), date(2025, 6, 30)),
        (date(2019, 1, 1), date(2018, 6, 30)),
    ],
)
def test_other_bounds_are_refused_with_the_valid_ones(start: date | None, end: date | None) -> None:
    with pytest.raises(ConfigError) as error:
        select_windows(windows(), start=start, end=end)

    message = str(error.value)
    assert "2017-01-01" in message
    assert "2024-12-31" in message
    # Mốc của cửa sổ còn khóa không được gợi ý.
    assert "2025-06-30" not in message
