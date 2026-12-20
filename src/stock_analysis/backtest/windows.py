"""Cửa sổ kiểm tra: tính từ cấu hình, không lưu thành bảng (`data-model.md`).

Cửa sổ nối tiếp, không chồng nhau, bắt đầu từ `test_windows.first`. Cửa sổ bắt đầu từ
`locked_from` trở đi bị khóa cho tới khi được mở (ghi trong `holdout_usage`).
"""

import calendar as month_calendar
from collections.abc import Collection, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Literal

from stock_analysis.config.schema import TestWindowsConfig
from stock_analysis.core.calendar import TradingCalendar
from stock_analysis.core.errors import ConfigError

WindowStatus = Literal["reusable", "locked", "consumed"]
# Tên ngắn cho các độ dài quen dùng: chữ cái đứng trước số thứ tự trong năm.
_LETTERS = {6: "H", 3: "Q"}


@dataclass(frozen=True)
class EvaluationWindow:
    """`actual_sessions` là số phiên thật có trong cửa sổ, có thể ít hơn khi thiếu dữ liệu."""

    window_id: str
    start: date
    end: date
    actual_sessions: int
    status: WindowStatus


def _add_months(day: date, months: int) -> date:
    year, month = divmod(day.year * 12 + day.month - 1 + months, 12)
    month += 1
    return date(year, month, min(day.day, month_calendar.monthrange(year, month)[1]))


def _window_id(start: date, months: int) -> str:
    aligned = start.day == 1 and (start.month - 1) % months == 0 if months <= 12 else False
    if not aligned:
        return start.isoformat()
    if months in _LETTERS:
        return f"{start.year}{_LETTERS[months]}{(start.month - 1) // months + 1}"
    if months == 12:
        return str(start.year)
    return f"{start.year}-{start.month:02d}"


def evaluation_windows(
    settings: TestWindowsConfig,
    *,
    calendar: TradingCalendar,
    opened: Collection[str] = (),
    data_until: date | None = None,
) -> list[EvaluationWindow]:
    """Mọi cửa sổ, cũ nhất trước.

    `opened` là các `window_id` đã mở. `data_until` là ngày dữ liệu cuối cùng, dùng để đếm độ
    dài thực; bỏ trống thì đếm cả cửa sổ.
    """
    months = settings.length_months
    found: list[EvaluationWindow] = []
    number = 0
    while (start := _add_months(settings.first, number * months)) <= settings.last:
        number += 1
        next_start = _add_months(settings.first, number * months)
        end = min(next_start - timedelta(days=1), settings.last)
        stop = min(end, calendar.valid_through, data_until or end)
        sessions = len(calendar.trading_days(start, stop)) if start <= stop else 0
        window_id = _window_id(start, months)
        status: WindowStatus = "reusable"
        if start >= settings.locked_from:
            status = "consumed" if window_id in opened else "locked"
        found.append(EvaluationWindow(window_id, start, end, sessions, status))
    return found


def _refused(problem: str, windows: Sequence[EvaluationWindow]) -> ConfigError:
    open_windows = [w for w in windows if w.status != "locked"]
    starts = ", ".join(w.start.isoformat() for w in open_windows)
    ends = ", ".join(w.end.isoformat() for w in open_windows)
    return ConfigError(f"{problem}. Mốc hợp lệ cho --from: {starts}. Cho --to: {ends}.")


def select_windows(
    windows: Sequence[EvaluationWindow],
    *,
    start: date | None = None,
    end: date | None = None,
) -> list[EvaluationWindow]:
    """Cửa sổ chạy được trong khoảng `start`–`end`; không có mốc nào thì mọi cửa sổ không khóa.

    `start` phải là ngày đầu, `end` phải là ngày cuối của một cửa sổ, và khoảng không được
    chứa cửa sổ khóa.
    """
    open_windows = [w for w in windows if w.status != "locked"]
    if start is None and end is None:
        return open_windows
    if start is not None and start not in {w.start for w in windows}:
        raise _refused(f"{start} không phải ngày đầu của cửa sổ nào", windows)
    if end is not None and end not in {w.end for w in windows}:
        raise _refused(f"{end} không phải ngày cuối của cửa sổ nào", windows)
    first = start or windows[0].start
    last = end or max((w.end for w in open_windows), default=windows[-1].end)
    chosen = [w for w in windows if w.start >= first and w.end <= last]
    if not chosen:
        raise _refused(f"Không có cửa sổ nào từ {first} đến {last}", windows)
    locked = [w.window_id for w in chosen if w.status == "locked"]
    if locked:
        raise _refused(f"Khoảng chọn có cửa sổ còn khóa: {', '.join(locked)}", windows)
    return chosen
