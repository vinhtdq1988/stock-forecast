"""VWAP theo kỳ và tỷ lệ khối lượng.

Cửa sổ không có giao dịch cho `NaN`: không có giá trị quy ước nào đúng.
"""

import numpy as np
import pandas as pd

from stock_analysis.indicators.smoothing import column, frame, rolling, safe_divide
from stock_analysis.registry import register_indicator


@register_indicator(
    id="vwap",
    version="1",
    inputs=("high", "low", "close", "volume"),
    outputs=("vwap",),
    defaults={"n": 20},
    min_lookback=lambda p: p["n"],
)
def vwap(bars: pd.DataFrame, n: int) -> pd.DataFrame:
    typical = (column(bars, "high") + column(bars, "low") + column(bars, "close")) / 3
    volume = column(bars, "volume")
    traded = rolling(typical * volume, n, np.sum)
    return frame(bars, n, vwap=safe_divide(traded, rolling(volume, n, np.sum), np.nan))


@register_indicator(
    id="volume_ratio",
    version="1",
    inputs=("volume",),
    outputs=("volume_ratio",),
    defaults={"n": 20},
    min_lookback=lambda p: p["n"],
)
def volume_ratio(bars: pd.DataFrame, n: int) -> pd.DataFrame:
    volume = column(bars, "volume")
    return frame(bars, n, volume_ratio=safe_divide(volume, rolling(volume, n, np.mean), np.nan))
