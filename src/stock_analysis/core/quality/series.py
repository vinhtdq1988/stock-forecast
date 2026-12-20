"""Quy tắc về chuỗi giá của một mã: nhảy giá, khối lượng bằng 0 kéo dài, chưa đủ lịch sử.

Bảng giá truyền vào gồm một mã, xếp theo ngày tăng dần.
"""

from bisect import bisect_right
from collections.abc import Collection
from datetime import date

import pandas as pd

from stock_analysis.core.models import QualityIssue


def price_jumps(
    bars: pd.DataFrame,
    *,
    band: float,
    tolerance: float,
    event_dates: Collection[date],
) -> list[QualityIssue]:
    """Giá đóng cửa đổi quá biên độ cộng dung sai mà không có sự kiện doanh nghiệp.

    Sự kiện giải thích được bước nhảy khi ngày của nó nằm sau phiên trước và không muộn hơn
    phiên đang xét. Với giá đã điều chỉnh thì truyền `event_dates` rỗng.
    """
    if bars.empty:
        return []
    events = sorted(event_dates)
    change = bars["close"] / bars["close"].shift() - 1
    previous = bars["date"].shift()
    issues = []
    for position in (change.abs() > band + tolerance).to_numpy().nonzero()[0]:
        day = bars["date"].iloc[position].date()
        since = previous.iloc[position].date()
        if bisect_right(events, day) > bisect_right(events, since):
            continue
        moved = float(change.iloc[position])
        issues.append(
            QualityIssue(
                symbol=bars["symbol"].iloc[position],
                date=day,
                rule="Q_PRICE_JUMP",
                severity="WARN",
                value=f"{moved:+.2%}",
                message=(
                    f"Giá đổi {moved:+.2%}, quá biên độ, mà không có sự kiện doanh nghiệp. "
                    "Có thể thiếu sự kiện."
                ),
            )
        )
    return issues


def zero_volume(bars: pd.DataFrame, *, max_streak: int) -> list[QualityIssue]:
    """Khối lượng bằng 0 quá `max_streak` phiên liền, có thể mã bị tạm ngừng."""
    empty = bars["volume"] == 0
    streaks = (empty != empty.shift()).cumsum()
    issues = []
    for _, streak in bars[empty].groupby(streaks[empty]):
        if len(streak) <= max_streak:
            continue
        first, last = streak["date"].iloc[0].date(), streak["date"].iloc[-1].date()
        issues.append(
            QualityIssue(
                symbol=streak["symbol"].iloc[0],
                date=first,
                rule="Q_ZERO_VOLUME",
                severity="WARN",
                value=str(len(streak)),
                message=f"Không có giao dịch {len(streak)} phiên liền, từ {first} đến {last}",
            )
        )
    return issues


def insufficient_history(
    bars: pd.DataFrame, *, min_sessions: int, history_start: date
) -> list[QualityIssue]:
    """Số phiên từ `history_start` ít hơn mức tối thiểu; ghi tại ngày dữ liệu mới nhất."""
    if bars.empty:
        return []
    sessions = int((bars["date"] >= pd.Timestamp(history_start)).sum())
    if sessions >= min_sessions:
        return []
    return [
        QualityIssue(
            symbol=bars["symbol"].iloc[-1],
            date=bars["date"].iloc[-1].date(),
            rule="Q_INSUFFICIENT",
            severity="INFO",
            value=str(sessions),
            message=(
                f"Chỉ có {sessions} phiên từ {history_start}, cần ít nhất {min_sessions} phiên"
            ),
        )
    ]
