"""Dự báo thật (F2.03 bước 4): tạo trước khi biết kết quả và không dùng dữ liệu sau ngày dự báo."""

from datetime import date, datetime, time
from zoneinfo import ZoneInfo

from stock_analysis.core.calendar import TradingCalendar


def is_live_eligible(
    *,
    as_of: date,
    created_at: datetime,
    data_cutoff: date,
    calendar: TradingCalendar,
    open_time: time,
    timezone: str,
) -> bool:
    """Đúng khi `created_at` trước giờ mở cửa phiên kế tiếp của `as_of` và `data_cutoff` ≤ `as_of`.

    Phiên kế tiếp theo lịch giao dịch, nên cuối tuần và ngày lễ kéo dài hạn chót.
    """
    opening = datetime.combine(calendar.next_trading_day(as_of), open_time, ZoneInfo(timezone))
    return data_cutoff <= as_of and created_at < opening
