"""Hợp nhất sự kiện nhập tay và sự kiện suy ra (research.md R6, `data-model.md`).

- Thứ tự ưu tiên: nhập tay, rồi nguồn ngoài, rồi suy ra (FR-022).
- Sự kiện nhập tay hợp lệ thay sự kiện suy ra cùng ngày; sự kiện nguồn ngoài cũng vậy.
- Nhập tay và nguồn ngoài khác số liệu: dùng nhập tay và báo xung đột nêu cả hai giá trị.
- Một mục nhập tay hỏng thì bỏ mọi mục nhập tay của mã trong ngày đó, dùng hệ số suy ra.
- Mục nhập tay không trùng ngày nào CafeF đổi thì thường là nhập lệch ngày: không suy ra thêm
  trong vùng `window_sessions` phiên quanh nó, để không điều chỉnh hai lần.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

from stock_analysis.core.calendar import TradingCalendar
from stock_analysis.core.models import ActionBatch, CorporateAction, RejectedEntry

# Tiền tố của cảnh báo xung đột trong danh sách cảnh báo; báo cáo dựa vào đó để tách mục riêng.
CONFLICT_PREFIX = "Xung đột nguồn: "


@dataclass(frozen=True)
class MergedActions:
    """Kết quả hợp nhất các nguồn sự kiện doanh nghiệp: sự kiện, cảnh báo và xung đột nguồn."""

    actions: tuple[CorporateAction, ...]
    warnings: tuple[str, ...]
    conflicts: tuple[str, ...] = ()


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


_Key = tuple[str, date, str, int]


def _key(action: CorporateAction) -> _Key:
    return (action.symbol, action.ex_date, action.type, action.seq)


def _figures(action: CorporateAction) -> str:
    named = (
        ("ratio", action.ratio),
        ("amount", action.amount),
        ("price", action.price),
        ("factor", action.factor),
    )
    return ", ".join(f"{name}={value:g}" for name, value in named if value is not None)


def _same_figures(first: CorporateAction, second: CorporateAction) -> bool:
    return (first.ratio, first.amount, first.price, first.factor) == (
        second.ratio,
        second.amount,
        second.price,
        second.factor,
    )


def _merge_external(
    external: ActionBatch,
    entered: Sequence[CorporateAction],
    calendar: TradingCalendar,
) -> tuple[list[CorporateAction], list[str], list[str]]:
    """Sự kiện ngoài còn dùng được, cảnh báo và các xung đột với bản nhập tay."""
    manual_by_key = {_key(a): a for a in entered}
    kept: list[CorporateAction] = []
    warnings: list[str] = []
    conflicts: list[str] = []
    for action in external.actions:
        if not _is_session(action.ex_date, calendar):
            warnings.append(
                f"{action.symbol} {action.ex_date}: bỏ qua sự kiện của nguồn {action.source}, "
                "ex_date không phải ngày giao dịch theo lịch"
            )
            continue
        typed = manual_by_key.get(_key(action))
        if typed is None:
            kept.append(action)
        elif not _same_figures(typed, action):
            conflicts.append(
                f"{action.symbol} {action.ex_date}: {action.type} nhập tay ({_figures(typed)}) "
                f"khác nguồn {action.source} ({_figures(action)}); dùng bản nhập tay"
            )
    return kept, warnings, conflicts


def merge_actions(
    manual: ActionBatch,
    inferred: Sequence[CorporateAction],
    *,
    external: ActionBatch | None = None,
    calendar: TradingCalendar,
    window_sessions: int,
) -> MergedActions:
    """Danh sách sự kiện cuối cùng, xếp theo mã, ngày, và các cảnh báo.

    Thứ tự ưu tiên: nhập tay, rồi nguồn ngoài (`external`), rồi suy ra. Cùng
    `(mã, ngày, loại, số thứ tự)` mà khác số liệu thì dùng bản nhập tay và ghi một xung đột.
    """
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
    outside, outside_warnings, conflicts = (
        _merge_external(external, entered, calendar) if external is not None else ([], [], [])
    )
    outside_days = {
        (a.symbol, a.ex_date)
        for a in (external.actions if external is not None else ())
        if _is_session(a.ex_date, calendar)
    }
    changed_days = {(a.symbol, a.ex_date) for a in inferred} | outside_days
    unmatched = sorted(entered_days - changed_days)

    warnings = [
        f"{r.symbol or '?'} {r.ex_date or '?'}: bỏ qua mục nhập tay, {r.reason}" for r in rejected
    ]
    warnings.extend(outside_warnings)
    kept = []
    for action in inferred:
        if (action.symbol, action.ex_date) in entered_days | outside_days:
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

    actions = sorted(
        [*entered, *outside, *kept], key=lambda a: (a.symbol, a.ex_date, a.type, a.seq)
    )
    return MergedActions(tuple(actions), tuple(warnings), tuple(conflicts))
