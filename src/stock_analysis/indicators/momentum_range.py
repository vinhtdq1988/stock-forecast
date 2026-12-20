"""Stochastic, Williams %R, CCI và ROC.

Cửa sổ không có biên độ (giá đứng yên) cho giá trị giữa miền: Stochastic 50, %R −50, CCI 0.
"""

import numpy as np
import pandas as pd
from numpy.lib.stride_tricks import sliding_window_view

from stock_analysis.indicators.smoothing import (
    column,
    frame,
    rolling,
    safe_divide,
    shift,
)
from stock_analysis.registry import register_indicator


def _position_in_range(bars: pd.DataFrame, n: int) -> np.ndarray:
    """Vị trí giá đóng cửa trong biên độ `n` phiên, từ 0 (đáy) đến 1 (đỉnh)."""
    highest = rolling(column(bars, "high"), n, np.max)
    lowest = rolling(column(bars, "low"), n, np.min)
    return safe_divide(column(bars, "close") - lowest, highest - lowest, 0.5)


@register_indicator(
    id="stochastic",
    version="1",
    inputs=("high", "low", "close"),
    outputs=("k", "d"),
    defaults={"n": 14, "smooth": 3, "d": 3},
    min_lookback=lambda p: p["n"] + p["smooth"] + p["d"] - 2,
)
def stochastic(bars: pd.DataFrame, n: int, smooth: int, d: int) -> pd.DataFrame:
    fast = 100 * _position_in_range(bars, n)
    slow = rolling(fast, smooth, np.mean)
    return frame(bars, n + smooth + d - 2, k=slow, d=rolling(slow, d, np.mean))


@register_indicator(
    id="williams_r",
    version="1",
    inputs=("high", "low", "close"),
    outputs=("williams_r",),
    defaults={"n": 14},
    min_lookback=lambda p: p["n"],
)
def williams_r(bars: pd.DataFrame, n: int) -> pd.DataFrame:
    return frame(bars, n, williams_r=100 * _position_in_range(bars, n) - 100)


@register_indicator(
    id="cci",
    version="1",
    inputs=("high", "low", "close"),
    outputs=("cci",),
    defaults={"n": 20},
    min_lookback=lambda p: p["n"],
)
def cci(bars: pd.DataFrame, n: int) -> pd.DataFrame:
    typical = (column(bars, "high") + column(bars, "low") + column(bars, "close")) / 3
    result = np.full(len(bars), np.nan)
    if len(bars) >= n:
        windows = sliding_window_view(typical, n)
        mean = windows.mean(axis=1)
        deviation = np.abs(windows - mean[:, None]).mean(axis=1)
        result[n - 1 :] = safe_divide(typical[n - 1 :] - mean, 0.015 * deviation, 0.0)
    return frame(bars, n, cci=result)


@register_indicator(
    id="roc",
    version="1",
    inputs=("close",),
    outputs=("roc",),
    defaults={"n": 10},
    min_lookback=lambda p: p["n"] + 1,
)
def roc(bars: pd.DataFrame, n: int) -> pd.DataFrame:
    close = column(bars, "close")
    return frame(bars, n + 1, roc=100 * (safe_divide(close, shift(close, n), 1.0) - 1))
