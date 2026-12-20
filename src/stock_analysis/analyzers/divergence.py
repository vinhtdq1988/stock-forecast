"""Phân kỳ giữa giá và RSI trên các đỉnh, đáy đã xác nhận (F5.03)."""

import numpy as np

from stock_analysis.analyzers.swings import swing_highs, swing_lows


def _last_two(positions: list[int], first_allowed: int) -> tuple[int, int] | None:
    """Hai swing gần nhất, khi cả hai nằm trong cửa sổ."""
    if len(positions) < 2 or positions[-2] < first_allowed:
        return None
    return positions[-2], positions[-1]


def find_divergence(
    high: np.ndarray, low: np.ndarray, rsi: np.ndarray, *, swing_window: int, window: int
) -> int:
    """1 là phân kỳ dương, −1 là phân kỳ âm, 0 là không có.

    Phân kỳ dương: đáy sau thấp hơn đáy trước nhưng RSI cao hơn. Âm: đỉnh sau cao hơn nhưng
    RSI thấp hơn. Cả hai swing phải nằm trong `window` phiên gần nhất. Có cả hai loại thì lấy
    loại có swing mới hơn; cùng phiên thì coi như không có.
    """
    first_allowed = len(rsi) - window
    bullish = bearish = -1
    bottoms = _last_two(swing_lows(low, swing_window), first_allowed)
    if bottoms is not None:
        before, after = bottoms
        if low[after] < low[before] and rsi[after] > rsi[before]:
            bullish = after
    tops = _last_two(swing_highs(high, swing_window), first_allowed)
    if tops is not None:
        before, after = tops
        if high[after] > high[before] and rsi[after] < rsi[before]:
            bearish = after
    return (bullish > bearish) - (bearish > bullish)
