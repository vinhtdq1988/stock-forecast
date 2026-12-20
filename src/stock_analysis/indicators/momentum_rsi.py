"""RSI của Wilder.

Giá không đổi (không tăng cũng không giảm) cho 50, tức trung tính.
"""

import numpy as np
import pandas as pd

from stock_analysis.indicators.smoothing import column, frame, safe_divide, shift, wilder
from stock_analysis.registry import register_indicator


@register_indicator(
    id="rsi",
    version="1",
    inputs=("close",),
    outputs=("rsi",),
    defaults={"n": 14},
    min_lookback=lambda p: p["n"] + 1,
)
def rsi(bars: pd.DataFrame, n: int) -> pd.DataFrame:
    close = column(bars, "close")
    change = close - shift(close)
    gain = wilder(np.where(change > 0, change, np.where(np.isnan(change), np.nan, 0.0)), n)
    loss = wilder(np.where(change < 0, -change, np.where(np.isnan(change), np.nan, 0.0)), n)
    total = gain + loss
    return frame(bars, n + 1, rsi=100 * safe_divide(gain, total, 0.5))
