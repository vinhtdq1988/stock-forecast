"""OBV, MFI và Chaikin A/D.

Phiên giá cao bằng giá thấp không góp vào Chaikin A/D. Cửa sổ không có dòng tiền cho MFI 50.
"""

import numpy as np
import pandas as pd

from stock_analysis.indicators.smoothing import column, frame, rolling, safe_divide, shift
from stock_analysis.registry import register_indicator


@register_indicator(
    id="obv",
    version="1",
    inputs=("close", "volume"),
    outputs=("obv",),
    min_lookback=lambda p: 1,
)
def obv(bars: pd.DataFrame) -> pd.DataFrame:
    """Như TA-Lib: bắt đầu bằng khối lượng phiên đầu."""
    close, volume = column(bars, "close"), column(bars, "volume")
    signed = np.sign(close - shift(close)) * volume
    signed[:1] = volume[:1]
    return frame(bars, 1, obv=np.cumsum(signed))


@register_indicator(
    id="mfi",
    version="1",
    inputs=("high", "low", "close", "volume"),
    outputs=("mfi",),
    defaults={"n": 14},
    min_lookback=lambda p: p["n"] + 1,
)
def mfi(bars: pd.DataFrame, n: int) -> pd.DataFrame:
    typical = (column(bars, "high") + column(bars, "low") + column(bars, "close")) / 3
    flow = typical * column(bars, "volume")
    change = typical - shift(typical)
    positive = np.where(change > 0, flow, 0.0)
    negative = np.where(change < 0, flow, 0.0)
    positive[:1] = negative[:1] = np.nan
    gained = rolling(positive, n, np.sum)
    total = gained + rolling(negative, n, np.sum)
    return frame(bars, n + 1, mfi=100 * safe_divide(gained, total, 0.5))


@register_indicator(
    id="chaikin_ad",
    version="1",
    inputs=("high", "low", "close", "volume"),
    outputs=("chaikin_ad",),
    min_lookback=lambda p: 1,
)
def chaikin_ad(bars: pd.DataFrame) -> pd.DataFrame:
    high, low, close = column(bars, "high"), column(bars, "low"), column(bars, "close")
    multiplier = safe_divide((close - low) - (high - close), high - low, 0.0)
    return frame(bars, 1, chaikin_ad=np.cumsum(multiplier * column(bars, "volume")))
