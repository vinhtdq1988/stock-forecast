"""Trang báo cáo tuần và gói tháng (spec 003, US5). Chỉ đọc.

Trang tính từ cơ sở dữ liệu lúc xem, bằng đúng hàm mà `sa report` dùng để ghi file. Vì vậy không cần
file có sẵn, và hai nơi có cùng nội dung.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime
from typing import Literal

from stock_analysis.config.schema import AppConfig
from stock_analysis.core.calendar import TradingCalendar
from stock_analysis.core.models import Language
from stock_analysis.pipeline.report import (
    PeriodicRepository,
    month_name,
    review_data,
    week_name,
    weekly_data,
)
from stock_analysis.reporting.locales import Locales
from stock_analysis.reporting.periodic_report import Section, review_page, weekly_page

PeriodicKind = Literal["weekly", "review"]
# Số kỳ gần nhất có trong danh sách chọn; kỳ cũ hơn vẫn mở được bằng tham số `date`.
MAX_PERIODS = 12


@dataclass(frozen=True)
class PeriodicView:
    """`day` là `None` khi chưa có dự báo nào. `periods` là (tên kỳ, phiên cuối có dự báo của kỳ),
    mới nhất trước."""

    kind: PeriodicKind
    day: date | None
    period: str
    title: str
    intro: tuple[str, ...]
    sections: tuple[Section, ...]
    periods: tuple[tuple[str, date], ...]


def _periods(days: Iterable[date], kind: PeriodicKind) -> tuple[tuple[str, date], ...]:
    name = week_name if kind == "weekly" else month_name
    # Ngày sau ghi đè ngày trước nên còn lại phiên cuối của mỗi kỳ.
    last = {name(day): day for day in sorted(days)}
    return tuple(list(last.items())[::-1][:MAX_PERIODS])


def periodic_view(
    *,
    repository: PeriodicRepository,
    config: AppConfig,
    calendar: TradingCalendar,
    now: datetime,
    locales: Locales,
    lang: Language,
    current_version: str,
    kind: PeriodicKind,
    day: date | None = None,
) -> PeriodicView:
    """Báo cáo của kỳ chứa `day` (mặc định: phiên gần nhất có dự báo)."""
    periods = _periods({item.as_of_date for item in repository.scoring_forecasts()}, kind)
    chosen = day or (periods[0][1] if periods else None)
    if chosen is None:
        return PeriodicView(kind, None, "", "", (), (), ())
    if kind == "weekly":
        week = weekly_data(
            repository=repository,
            config=config,
            session=chosen,
            now=now,
            current_version=current_version,
        )
        page, period = weekly_page(week, lang=lang, locales=locales), week_name(chosen)
    else:
        month = review_data(
            repository=repository,
            config=config,
            session=chosen,
            now=now,
            calendar=calendar,
            current_version=current_version,
        )
        page, period = review_page(month, lang=lang, locales=locales), month_name(chosen)
    return PeriodicView(kind, chosen, period, page.title, page.intro, page.sections, periods)
