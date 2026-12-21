"""Hợp nhất sự kiện nhập tay và sự kiện suy ra (research.md R6, `data-model.md`).

- Sự kiện nhập tay hợp lệ thay sự kiện suy ra cùng ngày.
- Một mục nhập tay hỏng thì bỏ mọi mục nhập tay của mã trong ngày đó, dùng hệ số suy ra.
- Mục nhập tay không trùng ngày nào CafeF đổi thì thường là nhập lệch ngày: không suy ra thêm
  trong vùng `window_sessions` phiên quanh nó, để không điều chỉnh hai lần.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

from stock_analysis.core.calendar import TradingCalendar
from stock_analysis.core.models import ActionBatch, CorporateAction, RejectedEntry


@dataclass(frozen=True)
class MergedActions:
    """Kết quả hợp nhất hai nguồn sự kiện doanh nghiệp: các sự kiện và cảnh báo."""

    actions: tuple[CorporateAction, ...]
    warnings: tuple[str, ...]


def _covered(day: date, calendar: TradingCalendar) -> bool:
    return calendar.valid_from <= day <= calendar.valid_through


def _is_session(day: date, calendar: TradingCalendar) -> bool:
    return _covered(day, calendar) and calendar.is_trading_day(day)


def _distance(first: date, second: date, calendar: TradingCalendar) -> int | None:
    """Số phiên giữa hai ngày; `None` khi lịch không phủ tới."""
    if not (_covered(first, calendar) and _covered(second, calendar)):
        return None
    start, end = sorted((first, second))
    return len([d for d in calendar.trading_days(start, end) if d != start])


def merge_actions(
    manual: ActionBatch,
    inferred: Sequence[CorporateAction],
    *,
    calendar: TradingCalendar,
    window_sessions: int,
) -> MergedActions:
    """Danh sách sự kiện cuối cùng, xếp theo mã, ngày, và các cảnh báo."""
    rejected = list(manual.rejected)
    for action in manual.actions:
        if not _is_session(action.ex_date, calendar):
            rejected.append(
                RejectedEntry(
                    symbol=action.symbol,
                    ex_date=action.ex_date,
                    reason="ex_date không phải ngày giao dịch theo lịch",
                )
            )

    broken = {(r.symbol, r.ex_date) for r in rejected if r.ex_date is not None}
    entered = [a for a in manual.actions if (a.symbol, a.ex_date) not in broken]
    entered_days = {(a.symbol, a.ex_date) for a in entered}
    changed_days = {(a.symbol, a.ex_date) for a in inferred}
    unmatched = sorted(entered_days - changed_days)

    warnings = [
        f"{r.symbol or '?'} {r.ex_date or '?'}: bỏ qua mục nhập tay, {r.reason}" for r in rejected
    ]
    kept = []
    for action in inferred:
        if (action.symbol, action.ex_date) in entered_days:
            continue
        near = None
        for symbol, day in unmatched:
            distance = _distance(day, action.ex_date, calendar) if symbol == action.symbol else None
            if distance is not None and distance <= window_sessions:
                near = day
                break
        if near is None:
            kept.append(action)
        else:
            warnings.append(
                f"{action.symbol}: sự kiện nhập tay ngày {near} có vẻ lệch ngày CafeF đổi giá "
                f"{action.ex_date}; không suy ra thêm ở ngày đó"
            )

    actions = sorted([*entered, *kept], key=lambda a: (a.symbol, a.ex_date, a.type, a.seq))
    return MergedActions(tuple(actions), tuple(warnings))
