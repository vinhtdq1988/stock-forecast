"""Ichimoku Kinko Hyo.

Không dịch mây (senkou) về tương lai và không dùng đường chikou: mỗi giá trị tại phiên *t*
chỉ tính từ các phiên đến *t*.
"""

import numpy as np
import pandas as pd

from stock_analysis.indicators.smoothing import column, frame, rolling
from stock_analysis.registry import register_indicator


@register_indicator(
    id="ichimoku",
    version="1",
    inputs=("high", "low"),
    outputs=("tenkan", "kijun", "senkou_a", "senkou_b"),
    defaults={"tenkan": 9, "kijun": 26, "senkou": 52},
    min_lookback=lambda p: max(p["tenkan"], p["kijun"], p["senkou"]),
)
def ichimoku(bars: pd.DataFrame, tenkan: int, kijun: int, senkou: int) -> pd.DataFrame:
    high, low = column(bars, "high"), column(bars, "low")

    def middle(n: int) -> np.ndarray:
        values: np.ndarray = (rolling(high, n, np.max) + rolling(low, n, np.min)) / 2
        return values

    conversion, base = middle(tenkan), middle(kijun)
    return frame(
        bars,
        max(tenkan, kijun, senkou),
        tenkan=conversion,
        kijun=base,
        senkou_a=(conversion + base) / 2,
        senkou_b=middle(senkou),
    )
