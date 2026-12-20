"""Vùng hỗ trợ và kháng cự: pivot cổ điển, đỉnh đáy gần nhất và dải Donchian (F5.04).

Mức thấp hơn giá là hỗ trợ, cao hơn là kháng cự, nên mức vừa bị phá vỡ tự đổi vai.
"""

import math
from collections.abc import Iterable

import numpy as np

from stock_analysis.analyzers.swings import swing_highs, swing_lows


def split_levels(levels: Iterable[float], price: float) -> dict[str, list[float]]:
    """Chia theo phía của `price`, mức gần giá nhất đứng trước."""
    found = sorted({float(level) for level in levels if math.isfinite(level) and level > 0})
    return {
        "supports": [level for level in reversed(found) if level < price],
        "resistances": [level for level in found if level > price],
    }


def key_levels(
    high: np.ndarray,
    low: np.ndarray,
    close: np.ndarray,
    *,
    upper: float,
    lower: float,
    swing_window: int,
) -> dict[str, list[float]]:
    """`upper`, `lower` là dải Donchian đến phiên trước; pivot tính từ phiên trước."""
    levels = [upper, lower]
    if len(close) >= 2:
        previous_high, previous_low = float(high[-2]), float(low[-2])
        pivot = (previous_high + previous_low + float(close[-2])) / 3
        span = previous_high - previous_low
        levels += [
            pivot,
            2 * pivot - previous_low,
            2 * pivot - previous_high,
            pivot + span,
            pivot - span,
        ]
    if tops := swing_highs(high, swing_window):
        levels.append(float(high[tops[-1]]))
    if bottoms := swing_lows(low, swing_window):
        levels.append(float(low[bottoms[-1]]))
    return split_levels(levels, float(close[-1]))
