"""Đối chiếu giá gốc và khối lượng giữa hai nguồn (FR-023): hàm thuần, không đọc kho hay mạng.

Chỉ so giá **gốc** (đóng cửa, khối lượng). Giá điều chỉnh không phải đầu vào, nên hai nguồn khác
quy ước điều chỉnh không gây lệch giả.

Khoảng so là giao của khoảng dữ liệu hai nguồn, cắt theo `window_sessions` phiên cuối. Ngày chỉ có
ở một nguồn nhưng nằm ngoài khoảng của nguồn kia không bị tính là thiếu.
"""

import statistics
from collections.abc import Mapping, Sequence
from datetime import date
from typing import NamedTuple

import pandas as pd

from stock_analysis.config.schema import ReconcileConfig
from stock_analysis.core.models import ReconcileResult, ReconcileRow

# Số dòng lệch lớn nhất giữ lại trong kết quả và báo cáo.
MAX_WORST_ROWS = 20


class RawBar(NamedTuple):
    """Giá đóng cửa gốc (đồng) và khối lượng (cổ phiếu) của một ngày."""

    close: float
    volume: float


def points_from_frame(frame: pd.DataFrame) -> dict[date, RawBar]:
    """Lấy giá đóng cửa và khối lượng từ bảng giá chuẩn; bỏ qua mọi cột khác."""
    days = pd.to_datetime(frame["date"]).dt.date
    return {
        day: RawBar(float(close), float(volume))
        for day, close, volume in zip(days, frame["close"], frame["volume"], strict=True)
    }


def compare(
    a: Mapping[date, RawBar],
    b: Mapping[date, RawBar],
    sessions: Sequence[date],
    settings: ReconcileConfig,
    *,
    symbol: str = "*",
    source_a: str = "a",
    source_b: str = "b",
) -> ReconcileResult:
    """So hai nguồn của một mã trên `sessions` (các phiên giao dịch đã biết).

    Kết luận `NO_DATA` khi không có ngày nào cả hai nguồn cùng có; `FAIL` khi tỷ lệ ngày lệch hoặc
    tỷ lệ ngày thiếu vượt ngưỡng (đúng bằng ngưỡng thì vẫn qua).
    """
    thresholds = {
        "window_sessions": float(settings.window_sessions),
        "close_rel_tol": settings.close_rel_tol,
        "volume_rel_tol": settings.volume_rel_tol,
        "max_mismatch_rate": settings.max_mismatch_rate,
        "max_missing_rate": settings.max_missing_rate,
    }

    def empty(span: list[date]) -> ReconcileResult:
        return ReconcileResult(
            symbol=symbol,
            source_a=source_a,
            source_b=source_b,
            date_from=span[0] if span else None,
            date_to=span[-1] if span else None,
            sessions=len(span),
            compared=0,
            only_a=0,
            only_b=0,
            close_mismatch=0,
            volume_mismatch=0,
            missing_rate=0.0,
            mismatch_rate=0.0,
            verdict="NO_DATA",
            thresholds=thresholds,
        )

    if not a or not b:
        return empty([])
    low, high = max(min(a), min(b)), min(max(a), max(b))
    window = sorted(set(sessions))[-settings.window_sessions :]
    span = [day for day in window if low <= day <= high]
    both = [day for day in span if day in a and day in b]
    if not both:
        return empty(span)

    only_a = sum(1 for day in span if day in a and day not in b)
    only_b = sum(1 for day in span if day in b and day not in a)
    rows = [_row(day, a[day], b[day]) for day in both]
    close_bad = {r.day for r in rows if r.close_rel_diff > settings.close_rel_tol}
    volume_bad = {r.day for r in rows if r.volume_rel_diff > settings.volume_rel_tol}
    bad = close_bad | volume_bad
    missing_rate = (only_a + only_b) / len(span)
    mismatch_rate = len(bad) / len(both)
    failed = mismatch_rate > settings.max_mismatch_rate or missing_rate > settings.max_missing_rate
    worst = sorted(
        (r for r in rows if r.day in bad),
        key=lambda r: (-max(r.close_rel_diff, r.volume_rel_diff), r.day),
    )[:MAX_WORST_ROWS]
    ratios = [a[day].close / b[day].close for day in both if b[day].close > 0]
    return ReconcileResult(
        symbol=symbol,
        source_a=source_a,
        source_b=source_b,
        date_from=span[0],
        date_to=span[-1],
        sessions=len(span),
        compared=len(both),
        only_a=only_a,
        only_b=only_b,
        close_mismatch=len(close_bad),
        volume_mismatch=len(volume_bad),
        missing_rate=missing_rate,
        mismatch_rate=mismatch_rate,
        verdict="FAIL" if failed else "PASS",
        median_ratio=statistics.median(ratios) if ratios else None,
        worst=tuple(worst),
        thresholds=thresholds,
    )


def _row(day: date, a: RawBar, b: RawBar) -> ReconcileRow:
    return ReconcileRow(
        day=day,
        close_a=a.close,
        close_b=b.close,
        volume_a=a.volume,
        volume_b=b.volume,
        close_rel_diff=_rel_diff(a.close, b.close),
        volume_rel_diff=_rel_diff(a.volume, b.volume),
    )


def _rel_diff(a: float, b: float) -> float:
    """Độ lệch tương đối so với `a`. Khi `a` bằng 0: 0 nếu `b` cũng 0, ngược lại 1 (lệch hết)."""
    if a == 0:
        return 0.0 if b == 0 else 1.0
    return abs(a - b) / abs(a)
