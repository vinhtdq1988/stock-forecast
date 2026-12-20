"""Năm thành phần của phương pháp xu hướng (F5.02). Mỗi điểm nằm từ −1 đến 1."""

from collections.abc import Sequence

# Thứ tự cố định, dùng cho lý do và metadata.
COMPONENTS = ("ma", "macd", "dmi", "ichimoku", "dow")


def sign(value: float) -> float:
    return float((value > 0) - (value < 0))


def ma_score(*, close: float, fast: float, slow: float, earlier_slow: float) -> float:
    """Ba dấu: đường nhanh so với đường chậm, giá so với đường chậm, độ dốc đường chậm."""
    return (sign(fast - slow) + sign(close - slow) + sign(slow - earlier_slow)) / 3


def macd_score(*, histogram: float, previous: float) -> float:
    """Hai dấu: histogram so với 0 và so với phiên trước."""
    return (sign(histogram) + sign(histogram - previous)) / 2


def dmi_score(*, plus: float, minus: float, adx: float, adx_trend: float) -> float:
    """Chiều theo +DI so với −DI, độ lớn theo ADX."""
    return sign(plus - minus) * min(adx / adx_trend, 1.0)


def ichimoku_score(
    *, close: float, senkou_a: float, senkou_b: float, tenkan: float, kijun: float
) -> float:
    """Hai dấu: giá so với mây (trong mây là 0) và tenkan so với kijun."""
    top, bottom = max(senkou_a, senkou_b), min(senkou_a, senkou_b)
    cloud = 1.0 if close > top else -1.0 if close < bottom else 0.0
    return (cloud + sign(tenkan - kijun)) / 2


def dow_score(highs: Sequence[float], lows: Sequence[float]) -> float:
    """Lý thuyết Dow: hai đỉnh và hai đáy gần nhất cùng cao dần (1) hoặc thấp dần (−1)."""
    if len(highs) < 2 or len(lows) < 2:
        return 0.0
    high_step, low_step = sign(highs[-1] - highs[-2]), sign(lows[-1] - lows[-2])
    return high_step if high_step == low_step else 0.0
