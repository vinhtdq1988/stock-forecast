"""Chia lịch sử thành các đoạn nằm giữa hai ngày sự kiện liên tiếp (R5).

Trong một đoạn, tập sự kiện có ngày không hưởng quyền ≤ *t* không đổi, nên chuỗi giá chỉ cần
điều chỉnh và chỉ báo chỉ cần tính một lần. Mỗi ngày cho cùng kết quả dù tính riêng hay tính
cả đoạn.
"""

from bisect import bisect_right
from collections.abc import Collection, Iterator
from dataclasses import dataclass
from datetime import date

import pandas as pd

from stock_analysis.core.adjustment.series import adjust_series
from stock_analysis.core.models import CorporateAction


@dataclass(frozen=True)
class Segment:
    """`bars` là mọi phiên đến ngày cuối cần phân tích của đoạn; `days` là các ngày đó."""

    bars: pd.DataFrame
    days: tuple[date, ...]


def split_segments(
    bars: pd.DataFrame,
    actions: Collection[CorporateAction],
    *,
    days: Collection[date] | None = None,
) -> Iterator[Segment]:
    """Các đoạn có chứa ít nhất một ngày cần phân tích, cũ nhất trước.

    `bars` là giá gốc của một mã. `days` là các ngày cần phân tích (mặc định: mọi phiên); ngày
    không có giá bị bỏ qua.
    """
    sessions = sorted(bars["date"].dt.date)
    wanted = sessions if days is None else sorted(set(days) & set(sessions))
    events = sorted({action.ex_date for action in actions})
    groups: dict[int, list[date]] = {}
    for day in wanted:
        groups.setdefault(bisect_right(events, day), []).append(day)
    for group in groups.values():
        yield Segment(adjust_series(bars, actions, as_of=group[-1]), tuple(group))
