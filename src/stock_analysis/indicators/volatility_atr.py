"""ATR của Wilder và kênh Keltner (EMA ± hệ số × ATR)."""

import pandas as pd

from stock_analysis.indicators.smoothing import column, ema, frame, true_range, wilder
from stock_analysis.registry import register_indicator


def _average_true_range(bars: pd.DataFrame, n: int) -> pd.Series:
    high, low, close = column(bars, "high"), column(bars, "low"), column(bars, "close")
    return pd.Series(wilder(true_range(high, low, close), n), index=bars.index)


@register_indicator(
    id="atr",
    version="1",
    inputs=("high", "low", "close"),
    outputs=("atr",),
    defaults={"n": 14},
    min_lookback=lambda p: p["n"] + 1,
)
def atr(bars: pd.DataFrame, n: int) -> pd.DataFrame:
    return frame(bars, n + 1, atr=_average_true_range(bars, n).to_numpy())


@register_indicator(
    id="keltner",
    version="1",
    inputs=("high", "low", "close"),
    outputs=("middle", "upper", "lower"),
    defaults={"n": 20, "multiplier": 2.0},
    min_lookback=lambda p: p["n"] + 1,
)
def keltner(bars: pd.DataFrame, n: int, multiplier: float) -> pd.DataFrame:
    middle = ema(column(bars, "close"), n)
    width = multiplier * _average_true_range(bars, n).to_numpy()
    return frame(bars, n + 1, middle=middle, upper=middle + width, lower=middle - width)
