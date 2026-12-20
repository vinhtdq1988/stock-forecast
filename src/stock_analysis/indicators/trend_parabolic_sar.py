"""Parabolic SAR của Wilder, khởi động giống TA-Lib.

`direction` là 1 khi đang theo chiều tăng (SAR nằm dưới giá), -1 khi theo chiều giảm.
"""

import numpy as np
import pandas as pd

from stock_analysis.indicators.smoothing import column, frame
from stock_analysis.registry import register_indicator


@register_indicator(
    id="sar",
    version="1",
    inputs=("high", "low"),
    outputs=("sar", "direction"),
    defaults={"step": 0.02, "maximum": 0.2},
    min_lookback=lambda p: 2,
)
def parabolic_sar(bars: pd.DataFrame, step: float, maximum: float) -> pd.DataFrame:
    high, low = column(bars, "high"), column(bars, "low")
    values = np.full(len(bars), np.nan)
    directions = np.full(len(bars), np.nan)
    if len(bars) >= 2:
        _run(high, low, step, maximum, values, directions)
    return frame(bars, 2, sar=values, direction=directions)


def _run(
    high: np.ndarray,
    low: np.ndarray,
    step: float,
    maximum: float,
    values: np.ndarray,
    directions: np.ndarray,
) -> None:
    fell = low[0] - low[1]
    rose = high[1] - high[0]
    long = not (fell > 0 and fell > rose)
    extreme = high[1] if long else low[1]
    sar = low[0] if long else high[0]
    acceleration = step
    last_high, last_low = high[1], low[1]
    for position in range(1, len(high)):
        previous_high, previous_low = last_high, last_low
        last_high, last_low = high[position], low[position]
        reversed_ = last_low <= sar if long else last_high >= sar
        if reversed_:
            long = not long
            clamp = min if long else max
            bounds = (previous_low, last_low) if long else (previous_high, last_high)
            sar = clamp(extreme, *bounds)
            values[position] = sar
            directions[position] = 1 if long else -1
            acceleration = step
            extreme = last_high if long else last_low
            sar = clamp(sar + acceleration * (extreme - sar), *bounds)
            continue
        values[position] = sar
        directions[position] = 1 if long else -1
        better = last_high > extreme if long else last_low < extreme
        if better:
            extreme = last_high if long else last_low
            acceleration = min(acceleration + step, maximum)
        sar = sar + acceleration * (extreme - sar)
        sar = min(sar, previous_low, last_low) if long else max(sar, previous_high, last_high)
