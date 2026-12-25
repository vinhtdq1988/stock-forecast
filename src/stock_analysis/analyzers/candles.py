"""Nhận diện mô hình nến (F5.06). Hàm thuần theo mảng.

Mỗi hàm xét nến cuối của mảng, tức ngày `t`; chỉ dùng nến đến `t`. Điều kiện ở
`contracts/analysis-methods.md`, mục `patterns`. Xu hướng ngữ cảnh do phương pháp xét, không ở đây.
"""

from dataclasses import dataclass

import numpy as np

from stock_analysis.config.schema import PatternsParams


@dataclass(frozen=True)
class Candle:
    """Một nến: giá mở, cao, thấp, đóng."""

    open: float
    high: float
    low: float
    close: float

    @property
    def body(self) -> float:
        return abs(self.close - self.open)

    @property
    def span(self) -> float:
        return self.high - self.low

    @property
    def colour(self) -> int:
        """1 là nến tăng, −1 là nến giảm, 0 là đóng bằng mở."""
        return (self.close > self.open) - (self.close < self.open)

    @property
    def upper_shadow(self) -> float:
        return self.high - max(self.open, self.close)

    @property
    def lower_shadow(self) -> float:
        return min(self.open, self.close) - self.low


def _single(bar: Candle, params: PatternsParams) -> list[str]:
    if bar.span <= 0:
        return []
    found = []
    share = bar.body / bar.span
    if share <= params.doji_body:
        found.append("CANDLE_DOJI")
    if share <= params.body_small:
        long_enough = params.shadow_long * bar.body
        short_enough = params.shadow_short * bar.span
        if bar.lower_shadow >= long_enough and bar.upper_shadow <= short_enough:
            found.append("CANDLE_HAMMER")
        if bar.upper_shadow >= long_enough and bar.lower_shadow <= short_enough:
            found.append("CANDLE_SHOOTING_STAR")
    return found


def _pair(before: Candle, bar: Candle) -> list[str]:
    if before.colour == 0 or bar.colour != -before.colour:
        return []
    side = "BULL" if bar.colour > 0 else "BEAR"
    low, high = sorted((bar.open, bar.close))
    old_low, old_high = sorted((before.open, before.close))
    if low <= old_low and high >= old_high and bar.body > before.body:
        return [f"CANDLE_ENGULFING_{side}"]
    if low >= old_low and high <= old_high and bar.body < before.body:
        return [f"CANDLE_HARAMI_{side}"]
    return []


def _star(first: Candle, middle: Candle, last: Candle, params: PatternsParams) -> list[str]:
    if first.span <= 0 or middle.span <= 0:
        return []
    long_first = first.body / first.span > params.body_small
    small_middle = middle.body / middle.span <= params.body_small
    if not (long_first and small_middle):
        return []
    half = (first.open + first.close) / 2
    if first.colour < 0 < last.colour and last.close > half:
        return ["CANDLE_MORNING_STAR"]
    if last.colour < 0 < first.colour and last.close < half:
        return ["CANDLE_EVENING_STAR"]
    return []


def candle_patterns(
    opens: np.ndarray,
    highs: np.ndarray,
    lows: np.ndarray,
    closes: np.ndarray,
    params: PatternsParams,
) -> list[tuple[str, int]]:
    """Các mô hình kết thúc ở nến cuối, mỗi mô hình kèm số nến của nó (1, 2 hoặc 3)."""
    count = min(len(closes), 3)
    bars = [
        Candle(float(opens[i]), float(highs[i]), float(lows[i]), float(closes[i]))
        for i in range(len(closes) - count, len(closes))
    ]
    if not bars:
        return []
    found = [(code, 1) for code in _single(bars[-1], params)]
    if count >= 2:
        found += [(code, 2) for code in _pair(bars[-2], bars[-1])]
    if count == 3:
        found += [(code, 3) for code in _star(bars[0], bars[1], bars[2], params)]
    return found
