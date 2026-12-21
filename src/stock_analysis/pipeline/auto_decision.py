"""Chọn phiên đích và việc cần làm cho `sa run auto` (R8). Toàn bộ là hàm thuần.

Một phiên “đã xong” khi mỗi mã có dự báo thật cho mọi khung, hoặc bị bỏ qua vì lý do không
đổi trong phiên đó: đang tạm ngừng, hoặc chưa đủ lịch sử (`data-model.md`).
"""

from collections.abc import Callable, Collection, Iterable, Sequence
from dataclasses import dataclass
from datetime import date, datetime, time
from typing import Literal
from zoneinfo import ZoneInfo

from stock_analysis.config.schema import MarketRulesConfig, ScheduleConfig
from stock_analysis.core.calendar import TradingCalendar
from stock_analysis.core.models import Instrument

Action = Literal["exit", "run", "missed"]


@dataclass(frozen=True)
class SymbolFacts:
    """Những gì đã biết về một mã trong một phiên."""

    symbol: str
    # Các khung đã có dự báo thật, cùng `model_spec_version` của cấu hình.
    live_horizons: frozenset[str]
    # Mã bị bỏ qua vì lý do không đổi (tạm ngừng, chưa đủ lịch sử).
    settled_skip: bool = False


@dataclass(frozen=True)
class Decision:
    """Quyết định của `sa run auto`: làm gì, cho phiên nào, với những mã nào và vì sao."""

    action: Action
    session: date
    symbols: tuple[str, ...]
    reason: str


def is_settled_skip(
    instrument: Instrument,
    price_dates: Collection[date],
    *,
    session: date,
    min_history_sessions: int,
    history_start: date,
) -> bool:
    """Mã bị bỏ qua tại `session` vì tạm ngừng hoặc chưa đủ lịch sử.

    Khi chưa có giá của đúng ngày đó thì chưa kết luận được gì về lịch sử (có thể chưa nạp,
    hoặc file sẽ được bổ sung), nên mã chưa xong.
    """
    if instrument.suspended_from is not None and session >= instrument.suspended_from:
        return True
    if session not in set(price_dates):
        return False
    sessions = sum(1 for day in price_dates if history_start <= day <= session)
    return sessions < min_history_sessions


def pending_symbols(facts: Iterable[SymbolFacts], horizons: Collection[str]) -> tuple[str, ...]:
    """Các mã chưa xong, theo thứ tự đã cho."""
    needed = set(horizons)
    return tuple(
        item.symbol for item in facts if not item.settled_skip and not needed <= item.live_horizons
    )


def target_session(
    now: datetime, *, calendar: TradingCalendar, first_run_time: time, timezone: str
) -> date:
    """Phiên giao dịch gần nhất đã tới giờ chạy đầu. Ngày nghỉ không tạo phiên mới."""
    local = now.astimezone(ZoneInfo(timezone))
    today = local.date()
    if calendar.is_trading_day(today) and local.time() >= first_run_time:
        return today
    return calendar.previous_trading_day(today)


def session_deadline(
    session: date, *, calendar: TradingCalendar, open_time: time, timezone: str
) -> datetime:
    """Hạn chót của phiên: giờ mở cửa phiên giao dịch kế tiếp."""
    return datetime.combine(calendar.next_trading_day(session), open_time, ZoneInfo(timezone))


def decide(
    *,
    now: datetime,
    calendar: TradingCalendar,
    schedule: ScheduleConfig,
    market: MarketRulesConfig,
    horizons: Collection[str],
    facts_of: Callable[[date], Sequence[SymbolFacts]],
) -> Decision:
    """Việc cần làm lúc `now`. `facts_of(phiên)` cho tình trạng từng mã của phiên đó."""
    session = target_session(
        now,
        calendar=calendar,
        first_run_time=schedule.first_run_time,
        timezone=market.timezone,
    )
    pending = pending_symbols(facts_of(session), horizons)
    if not pending:
        return Decision("exit", session, (), f"Phiên {session} đã xong")
    deadline = session_deadline(
        session, calendar=calendar, open_time=market.open_time, timezone=market.timezone
    )
    names = ", ".join(pending)
    if now >= deadline:
        reason = (
            f"Bị lỡ phiên {session}: phiên kế tiếp đã mở cửa lúc {deadline:%H:%M %d/%m/%Y} "
            f"mà chưa có dự báo thật cho {names}"
        )
        return Decision("missed", session, pending, reason)
    return Decision("run", session, pending, f"Phiên {session} chưa xong: cần chạy cho {names}")
