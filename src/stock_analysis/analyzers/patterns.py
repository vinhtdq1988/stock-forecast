"""Phương pháp nến và mô hình giá `patterns` (F5.06).

Mô hình nến chỉ cho hướng khi hợp xu hướng ngữ cảnh; hai đỉnh, hai đáy cho hướng khi đã phá đường
cổ. Mọi mã xuất hiện tại `t` được ghi vào `metadata["events"]`, kể cả khi tín hiệu rỗng, để thống
kê từng mô hình (`backtest/pattern_stats.py`).
"""

from collections.abc import Mapping, Sequence
from typing import ClassVar

import numpy as np

from stock_analysis.analyzers.candles import candle_patterns
from stock_analysis.analyzers.price_patterns import price_patterns
from stock_analysis.config.schema import PatternsParams
from stock_analysis.core.context import AnalysisContext
from stock_analysis.core.models import DataRequirements, Direction, Reason, Signal
from stock_analysis.registry import register_analyzer

PATTERN_DIRECTIONS: Mapping[str, Direction] = {
    "CANDLE_ENGULFING_BULL": 1,
    "CANDLE_ENGULFING_BEAR": -1,
    "CANDLE_HARAMI_BULL": 1,
    "CANDLE_HARAMI_BEAR": -1,
    "CANDLE_HAMMER": 1,
    "CANDLE_SHOOTING_STAR": -1,
    "CANDLE_DOJI": 0,
    "CANDLE_MORNING_STAR": 1,
    "CANDLE_EVENING_STAR": -1,
    "PRICE_DOUBLE_TOP": -1,
    "PRICE_DOUBLE_BOTTOM": 1,
}


_REASON_TEXTS: Mapping[str, str] = {
    "CANDLE_ENGULFING_BULL": "Nến nhấn chìm tăng",
    "CANDLE_ENGULFING_BEAR": "Nến nhấn chìm giảm",
    "CANDLE_HARAMI_BULL": "Nến harami tăng",
    "CANDLE_HARAMI_BEAR": "Nến harami giảm",
    "CANDLE_HAMMER": "Nến búa sau đà giảm",
    "CANDLE_SHOOTING_STAR": "Nến sao băng sau đà tăng",
    "CANDLE_DOJI": "Nến doji",
    "CANDLE_MORNING_STAR": "Cụm nến sao mai",
    "CANDLE_EVENING_STAR": "Cụm nến sao hôm",
    "PRICE_DOUBLE_TOP": "Hai đỉnh đã phá đường cổ",
    "PRICE_DOUBLE_BOTTOM": "Hai đáy đã phá đường cổ",
}


def context_trend(closes: np.ndarray, *, bars: int, params: PatternsParams) -> int:
    """Xu hướng (1, −1, 0) ngay trước mô hình gồm `bars` nến cuối."""
    end = len(closes) - bars - 1
    start = end - params.context_sessions
    if start < 0:
        return 0
    move = closes[end] / closes[start] - 1
    return int(move >= params.context_move) - int(move <= -params.context_move)


@register_analyzer("patterns")
class PatternsAnalyzer:
    """Phương pháp nến đảo chiều và mô hình giá, độ mạnh và độ tin cậy là hằng số."""

    id = "patterns"
    version = "1"
    Params = PatternsParams
    REASON_CODES: ClassVar[Mapping[str, Direction]] = PATTERN_DIRECTIONS

    def __init__(self, params: PatternsParams) -> None:
        self.params = params
        self.requires = DataRequirements(min_sessions=params.min_sessions)

    def analyze(self, ctx: AnalysisContext) -> Sequence[Signal]:
        bars = ctx.bars
        opens = bars["open"].to_numpy("float64")
        highs = bars["high"].to_numpy("float64")
        lows = bars["low"].to_numpy("float64")
        closes = bars["close"].to_numpy("float64")

        events: list[str] = []
        fitting: list[str] = []
        for code, size in candle_patterns(opens, highs, lows, closes, self.params):
            events.append(code)
            wanted = PATTERN_DIRECTIONS[code]
            # Mô hình đảo chiều tăng cần xu hướng giảm trước đó, và ngược lại.
            if wanted and context_trend(closes, bars=size, params=self.params) == -wanted:
                fitting.append(code)
        shapes = price_patterns(highs, lows, closes, self.params)
        events += shapes
        fitting += shapes

        total = sum(PATTERN_DIRECTIONS[code] for code in fitting)
        direction: Direction = 1 if total > 0 else -1 if total < 0 else 0
        rationale = tuple(
            Reason(code=code, text=_REASON_TEXTS[code])
            for code in fitting
            if PATTERN_DIRECTIONS[code] == direction and direction
        )
        return [
            Signal(
                symbol=ctx.symbol,
                as_of_date=ctx.as_of,
                analyzer_id=self.id,
                analyzer_version=self.version,
                horizon=horizon,
                direction=direction,
                strength=self.params.strength if direction else 0.0,
                confidence=self.params.confidence if direction else 0.0,
                rationale=rationale,
                metadata={"events": list(events)},
            )
            for horizon in ctx.horizons
        ]
