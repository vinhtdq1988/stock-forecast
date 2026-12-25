"""Hai đỉnh và hai đáy (F5.06), dựng từ swing **đã xác nhận**.

Mô hình chỉ tính tại phiên giá đóng cửa phá đường cổ lần đầu kể từ đỉnh (đáy) thứ hai.
"""

import numpy as np

from stock_analysis.analyzers.swings import swing_highs, swing_lows
from stock_analysis.config.schema import PatternsParams


def _double(
    extremes: np.ndarray,
    opposite: np.ndarray,
    closes: np.ndarray,
    positions: list[int],
    params: PatternsParams,
) -> bool:
    """Cho hai đỉnh. Hai đáy dùng cùng hàm với giá đổi dấu."""
    if len(positions) < 2:
        return False
    first, second = positions[-2], positions[-1]
    if first < len(closes) - params.pattern_lookback:
        return False
    gap = abs(extremes[second] - extremes[first]) / abs(extremes[first])
    if gap > params.peak_tolerance:
        return False
    neckline = float(opposite[first : second + 1].min())
    after = closes[second + 1 :]
    return bool(len(after) and after[-1] < neckline and (after[:-1] >= neckline).all())


def price_patterns(
    highs: np.ndarray, lows: np.ndarray, closes: np.ndarray, params: PatternsParams
) -> list[str]:
    """Mã mô hình giá xuất hiện ở phiên cuối của mảng."""
    found = []
    if _double(highs, lows, closes, swing_highs(highs, params.swing_window), params):
        found.append("PRICE_DOUBLE_TOP")
    if _double(-lows, -highs, -closes, swing_lows(lows, params.swing_window), params):
        found.append("PRICE_DOUBLE_BOTTOM")
    return found
