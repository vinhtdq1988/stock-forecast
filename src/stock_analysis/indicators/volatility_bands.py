"""Bollinger, Donchian và độ lệch chuẩn lợi suất.

Bollinger dùng độ lệch chuẩn của tổng thể (như TA-Lib). Dải không có độ rộng cho `pct_b` 0,5.
"""

import math

import numpy as np
import pandas as pd

from stock_analysis.indicators.smoothing import (
    column,
    frame,
    rolling,
    safe_divide,
    shift,
)
from stock_analysis.registry import register_indicator


def _sample_deviation(windows: np.ndarray, axis: int) -> np.ndarray:
    values: np.ndarray = np.std(windows, axis=axis, ddof=1)
    return values


@register_indicator(
    id="bollinger",
    version="1",
    inputs=("close",),
    outputs=("middle", "upper", "lower", "bandwidth", "pct_b"),
    defaults={"n": 20, "k": 2.0},
    min_lookback=lambda p: p["n"],
)
def bollinger(bars: pd.DataFrame, n: int, k: float) -> pd.DataFrame:
    close = column(bars, "close")
    middle = rolling(close, n, np.mean)
    spread = k * rolling(close, n, np.std)
    upper, lower = middle + spread, middle - spread
    return frame(
        bars,
        n,
        middle=middle,
        upper=upper,
        lower=lower,
        bandwidth=safe_divide(upper - lower, middle, 0.0),
        pct_b=safe_divide(close - lower, upper - lower, 0.5),
    )


@register_indicator(
    id="donchian",
    version="1",
    inputs=("high", "low"),
    outputs=("upper", "lower", "upper_prev", "lower_prev"),
    defaults={"n": 20},
    min_lookback=lambda p: p["n"],
)
def donchian(bars: pd.DataFrame, n: int) -> pd.DataFrame:
    """`upper_prev`, `lower_prev` chỉ dùng đến phiên trước, để xét phá vỡ."""
    upper = rolling(column(bars, "high"), n, np.max)
    lower = rolling(column(bars, "low"), n, np.min)
    return frame(
        bars, n, upper=upper, lower=lower, upper_prev=shift(upper), lower_prev=shift(lower)
    )


@register_indicator(
    id="volatility",
    version="1",
    inputs=("close",),
    outputs=("volatility",),
    defaults={"n": 20, "periods_per_year": 252},
    min_lookback=lambda p: p["n"] + 1,
)
def volatility(bars: pd.DataFrame, n: int, periods_per_year: int) -> pd.DataFrame:
    """Độ lệch chuẩn mẫu của lợi suất `n` phiên, quy ra một năm."""
    close = column(bars, "close")
    returns = safe_divide(close, shift(close), 1.0) - 1
    deviation = rolling(returns, n, _sample_deviation)
    return frame(bars, n + 1, volatility=deviation * math.sqrt(periods_per_year))
