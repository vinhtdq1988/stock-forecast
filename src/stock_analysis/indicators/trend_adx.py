"""ADX và DMI của Wilder, khởi động giống TA-Lib.

Phiên không có biên độ (giá đứng yên) cho +DI, −DI và DX bằng 0.
"""

import numpy as np
import pandas as pd

from stock_analysis.indicators.smoothing import (
    column,
    frame,
    safe_divide,
    shift,
    true_range,
    wilder,
)
from stock_analysis.registry import register_indicator


@register_indicator(
    id="adx",
    version="1",
    inputs=("high", "low", "close"),
    outputs=("adx", "plus_di", "minus_di"),
    defaults={"n": 14},
    min_lookback=lambda p: 2 * p["n"],
)
def adx(bars: pd.DataFrame, n: int) -> pd.DataFrame:
    high, low, close = column(bars, "high"), column(bars, "low"), column(bars, "close")
    rose = high - shift(high)
    fell = shift(low) - low
    plus = np.where((rose > 0) & (rose > fell), rose, 0.0)
    minus = np.where((fell > 0) & (fell > rose), fell, 0.0)

    ranges = _running_sum(true_range(high, low, close), n)
    plus_di = 100 * safe_divide(_running_sum(plus, n), ranges, 0.0)
    minus_di = 100 * safe_divide(_running_sum(minus, n), ranges, 0.0)
    dx = 100 * safe_divide(np.abs(plus_di - minus_di), plus_di + minus_di, 0.0)
    return frame(bars, 2 * n, adx=wilder(dx, n), plus_di=plus_di, minus_di=minus_di)


def _running_sum(values: np.ndarray, n: int) -> np.ndarray:
    """Tổng làm mượt của Wilder: mốc là tổng các dòng 1…n−1, giá trị đầu ở dòng n."""
    result = np.full(len(values), np.nan)
    if len(values) <= n:
        return result
    current = float(values[1:n].sum())
    for position in range(n, len(values)):
        current = current - current / n + float(values[position])
        result[position] = current
    return result
