"""Quy tắc về ngày: thiếu, thừa, cũ, lệch giữa ba file (F3.02, FR-012, FR-016).

Ngày nằm ngoài khoảng file lịch phủ tới thì không xét, vì lịch không trả lời được. Ví dụ
VNINDEX có từ năm 2000 còn lịch bắt đầu từ 2006.
"""

from collections.abc import Collection
from datetime import date

from stock_analysis.core.calendar import TradingCalendar
from stock_analysis.core.models import QualityIssue, QualityRule

# Tên ba nơi có ngày giao dịch, theo thứ tự ghi trong `value`.
_FILES = {"raw": "file giá gốc", "adjusted": "file giá điều chỉnh", "index": "VNINDEX"}


def _issue(
    symbol: str, day: date, rule: QualityRule, message: str, value: str | None = None
) -> QualityIssue:
    return QualityIssue(
        symbol=symbol, date=day, rule=rule, severity="WARN", value=value, message=message
    )


def _covered(dates: Collection[date], calendar: TradingCalendar) -> set[date]:
    return {day for day in dates if calendar.valid_from <= day <= calendar.valid_through}


def missing_days(
    symbol: str, dates: Collection[date], calendar: TradingCalendar
) -> list[QualityIssue]:
    """Phiên theo lịch, giữa ngày đầu và ngày cuối của dữ liệu, mà không có dữ liệu."""
    have = _covered(dates, calendar)
    if not have:
        return []
    start = max(min(dates), calendar.valid_from)
    end = min(max(dates), calendar.valid_through)
    return [
        _issue(symbol, day, "Q_MISSING_DAY", "Là phiên giao dịch nhưng không có dữ liệu")
        for day in calendar.trading_days(start, end)
        if day not in have
    ]


def extra_days(
    symbol: str, dates: Collection[date], calendar: TradingCalendar
) -> list[QualityIssue]:
    """Có dữ liệu vào ngày lịch ghi là không giao dịch."""
    return [
        _issue(symbol, day, "Q_EXTRA_DAY", "Có dữ liệu vào ngày nghỉ")
        for day in sorted(_covered(dates, calendar))
        if not calendar.is_trading_day(day)
    ]


def stale(symbol: str, dates: Collection[date], *, latest_session: date) -> list[QualityIssue]:
    """Ngày dữ liệu mới nhất cũ hơn phiên gần nhất."""
    if not dates or max(dates) >= latest_session:
        return []
    newest = max(dates)
    return [
        _issue(
            symbol,
            newest,
            "Q_STALE",
            f"Dữ liệu mới nhất là {newest}, phiên gần nhất là {latest_session}",
        )
    ]


def file_date_gaps(
    symbol: str,
    *,
    raw: Collection[date],
    adjusted: Collection[date],
    index: Collection[date],
) -> list[QualityIssue]:
    """Ngày có ở ít nhất một trong ba nơi nhưng thiếu ở nơi khác.

    Chỉ xét từ phiên đầu tiên có giá gốc đến ngày mới nhất của hai file giá, vì file giá điều
    chỉnh và VNINDEX có thể có lịch sử dài hơn.
    """
    if not raw:
        return []
    start, end = min(raw), max([*raw, *adjusted])
    present = {"raw": set(raw), "adjusted": set(adjusted), "index": set(index)}
    every = sorted(day for day in set().union(*present.values()) if start <= day <= end)
    issues = []
    for day in every:
        absent = [name for name in _FILES if day not in present[name]]
        if absent:
            where = ", ".join(_FILES[name] for name in absent)
            issues.append(
                _issue(symbol, day, "Q_FILE_DATE_GAP", f"Thiếu ở {where}", ",".join(absent))
            )
    return issues


def index_vs_calendar(
    code: str, dates: Collection[date], calendar: TradingCalendar
) -> list[QualityIssue]:
    """Lịch khác với ngày có dữ liệu chỉ số: thường là file lịch nghỉ cần sửa."""
    issues = [*missing_days(code, dates, calendar), *extra_days(code, dates, calendar)]
    return sorted(issues, key=lambda issue: issue.date)
