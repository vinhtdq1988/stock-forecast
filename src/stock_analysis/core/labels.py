"""Nhãn xu thế thực tế (F6.01): `UP`, `SIDEWAYS`, `DOWN` hoặc chưa có.

Phiên đích đếm theo **lịch giao dịch**, không theo số dòng. Phiên đích không có giá thì không
có nhãn. Giá truyền vào phải là giá đã điều chỉnh, để ngày hưởng quyền không thành giảm giả.
"""

import math
from bisect import bisect_right
from typing import Literal

import pandas as pd

from stock_analysis.config.schema import LabelsConfig
from stock_analysis.core.calendar import TradingCalendar

LABELS_VERSION = "labels@1"

Label = Literal["UP", "SIDEWAYS", "DOWN"]


def classify_return(change: float, threshold: float) -> Label:
    """Nhãn của một lợi suất: vượt `threshold` là `UP`/`DOWN`, đúng bằng ngưỡng là `SIDEWAYS`."""
    return "UP" if change > threshold else "DOWN" if change < -threshold else "SIDEWAYS"


def make_labels(
    bars: pd.DataFrame,
    horizon: str,
    *,
    labels: LabelsConfig,
    calendar: TradingCalendar,
    atr14: pd.Series,
) -> pd.Series:
    """Nhãn của khung `horizon` cho từng dòng, cùng chỉ mục với `bars`.

    `atr14` cùng chỉ mục với `bars`, tính tại chính ngày đó; chỉ dùng khi `method` là `atr`.
    """
    count = labels.horizons[horizon]
    result = pd.Series([None] * len(bars), index=bars.index, dtype=object)
    if bars.empty:
        return result
    days = list(bars["date"].dt.date)
    closes = [float(value) for value in bars["close"]]
    price_of = dict(zip(days, closes, strict=True))
    sessions = calendar.trading_days(
        max(min(days), calendar.valid_from), min(max(days), calendar.valid_through)
    )
    ranges = atr14.reindex(bars.index)

    for key, day, close, atr in zip(bars.index, days, closes, ranges, strict=True):
        position = bisect_right(sessions, day) + count - 1
        if position >= len(sessions) or close <= 0:
            continue
        target = price_of.get(sessions[position])
        if target is None:
            continue
        if labels.method == "atr":
            threshold = labels.k * float(atr) / close * math.sqrt(count)
        else:
            threshold = labels.fixed_pct[horizon]
        if math.isnan(threshold):
            continue
        result[key] = classify_return(target / close - 1, threshold)
    return result
