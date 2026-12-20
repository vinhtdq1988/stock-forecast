"""SMA, EMA và MACD."""

import numpy as np
import pandas as pd

from stock_analysis.indicators.smoothing import column, ema, frame, rolling
from stock_analysis.registry import register_indicator


@register_indicator(
    id="sma",
    version="1",
    inputs=("close",),
    outputs=("sma",),
    defaults={"n": 20},
    min_lookback=lambda p: p["n"],
)
def sma(bars: pd.DataFrame, n: int) -> pd.DataFrame:
    return frame(bars, n, sma=rolling(column(bars, "close"), n, np.mean))


@register_indicator(
    id="ema",
    version="1",
    inputs=("close",),
    outputs=("ema",),
    defaults={"n": 20},
    min_lookback=lambda p: p["n"],
)
def exponential(bars: pd.DataFrame, n: int) -> pd.DataFrame:
    return frame(bars, n, ema=ema(column(bars, "close"), n))


@register_indicator(
    id="macd",
    version="1",
    inputs=("close",),
    outputs=("macd", "signal", "histogram"),
    defaults={"fast": 12, "slow": 26, "signal": 9},
    min_lookback=lambda p: p["slow"] + p["signal"] - 1,
)
def macd(bars: pd.DataFrame, fast: int, slow: int, signal: int) -> pd.DataFrame:
    """Như TA-Lib: hai đường EMA bắt đầu cùng một dòng, là dòng đầu tiên của đường chậm."""
    close = column(bars, "close")
    late = np.full(len(close), np.nan)
    late[slow - fast :] = close[slow - fast :]
    line = ema(late, fast) - ema(close, slow)
    smoothed = ema(line, signal)
    return frame(bars, slow + signal - 1, macd=line, signal=smoothed, histogram=line - smoothed)
