"""Phương pháp xu hướng `trend` (F5.02): gộp năm thành phần theo trọng số của từng khung.

Khi không có hướng và ADX thấp, tín hiệu mang nhận định “đi ngang” với cường độ lớn hơn 0
(R11).
"""

import math
from collections.abc import Mapping, Sequence
from typing import Any, ClassVar

from stock_analysis.analyzers.levels import split_levels
from stock_analysis.analyzers.swings import swing_highs, swing_lows
from stock_analysis.analyzers.trend_components import (
    COMPONENTS,
    dmi_score,
    dow_score,
    ichimoku_score,
    ma_score,
    macd_score,
)
from stock_analysis.config.schema import ComponentWeights, TrendParams
from stock_analysis.core.context import AnalysisContext
from stock_analysis.core.models import DataRequirements, Direction, Reason, Signal
from stock_analysis.registry import register_analyzer

# Sai số khi so `|score|` với `dead_zone`, để làm tròn số thực không đổi kết quả.
_TOLERANCE = 1e-12
_NAMES = {
    "ma": "Đường trung bình",
    "macd": "MACD",
    "dmi": "ADX/DMI",
    "ichimoku": "Ichimoku",
    "dow": "Đỉnh đáy (Dow)",
}


def combine_components(
    scores: Mapping[str, float], weights: ComponentWeights | None
) -> tuple[float, float]:
    """`score` = Σwx / Σw và mức đồng thuận `g` = |Σwx| / Σw|x|. Không có `weights` là bằng nhau."""
    values = dict.fromkeys(COMPONENTS, 1.0) if weights is None else weights.model_dump()
    weighted = sum(values[name] * scores[name] for name in COMPONENTS)
    spread = sum(values[name] * abs(scores[name]) for name in COMPONENTS)
    score = weighted / sum(values[name] for name in COMPONENTS)
    agreement = abs(weighted) / spread if spread else 0.0
    return score, min(agreement, 1.0)


def judge(
    score: float, agreement: float, adx: float, params: TrendParams
) -> tuple[Direction, float, float]:
    """Hướng, cường độ và độ tin cậy theo bảng ở F5.02 bước 6."""
    strength_of_trend = min(adx / params.adx_trend, 1.0)
    if abs(score) >= params.dead_zone - _TOLERANCE:
        direction: Direction = 1 if score > 0 else -1
        return direction, min(abs(score), 1.0), (strength_of_trend + agreement) / 2
    if adx < params.adx_flat:
        return 0, max(1 - abs(score) / params.dead_zone, 0.0), 1 - strength_of_trend
    return 0, 0.0, 0.0


@register_analyzer("trend")
class TrendAnalyzer:
    """Phương pháp xu thế: gộp năm thành phần theo trọng số của từng khung (F5.02)."""

    id = "trend"
    version = "1"
    Params = TrendParams
    # Mọi mã `Reason.code` của phương pháp và hướng nó nghiêng về. Mỗi mã có mẫu câu ở cả hai file
    # `locales/*.yaml` (FR-012). Khai báo này không đổi đầu ra nên không đổi `version`.
    REASON_CODES: ClassVar[Mapping[str, Direction]] = {
        **{f"TREND_{name.upper()}_UP": 1 for name in COMPONENTS},
        **{f"TREND_{name.upper()}_DOWN": -1 for name in COMPONENTS},
        "TREND_FLAT": 0,
    }

    def __init__(self, params: TrendParams) -> None:
        self.params = params
        self.requires = DataRequirements(
            indicators=("sma", "macd", "adx", "ichimoku"),
            # Đường chậm cộng độ dốc; Ichimoku cần 52 phiên.
            min_sessions=max(params.slow + params.slope_sessions, 52),
        )

    def analyze(self, ctx: AnalysisContext) -> Sequence[Signal]:
        read = self._read(ctx)
        if read is None:
            return [self._signal(ctx, horizon, 0, 0.0, 0.0) for horizon in ctx.horizons]
        scores, metadata = read
        signals = []
        for horizon in ctx.horizons:
            score, agreement = combine_components(
                scores, self.params.component_weights.get(horizon)
            )
            direction, strength, confidence = judge(score, agreement, metadata["adx"], self.params)
            signals.append(
                self._signal(
                    ctx,
                    horizon,
                    direction,
                    strength,
                    confidence,
                    rationale=self._reasons(scores, direction, strength, metadata["adx"]),
                    metadata={**metadata, "score": score, "agreement": agreement},
                )
            )
        return signals

    def _read(self, ctx: AnalysisContext) -> tuple[dict[str, float], dict[str, Any]] | None:
        """Điểm năm thành phần tại `as_of`; `None` khi còn giá trị chưa tính được."""
        bars = ctx.bars
        fast = ctx.indicator("sma", n=self.params.fast)["sma"]
        slow = ctx.indicator("sma", n=self.params.slow)["sma"]
        histogram = ctx.indicator("macd")["histogram"]
        dmi = ctx.indicator("adx").iloc[-1]
        cloud = ctx.indicator("ichimoku").iloc[-1]
        close = float(bars["close"].iloc[-1])
        needed = {
            "fast_sma": float(fast.iloc[-1]),
            "slow_sma": float(slow.iloc[-1]),
            "earlier_slow_sma": float(slow.iloc[-1 - self.params.slope_sessions]),
            "histogram": float(histogram.iloc[-1]),
            "previous_histogram": float(histogram.iloc[-2]),
            "adx": float(dmi["adx"]),
            "plus_di": float(dmi["plus_di"]),
            "minus_di": float(dmi["minus_di"]),
            **{name: float(cloud[name]) for name in ("tenkan", "kijun", "senkou_a", "senkou_b")},
        }
        if any(math.isnan(value) for value in needed.values()):
            return None

        window = self.params.swing_window
        high, low = bars["high"].to_numpy("float64"), bars["low"].to_numpy("float64")
        highs = [float(high[i]) for i in swing_highs(high, window)[-2:]]
        lows = [float(low[i]) for i in swing_lows(low, window)[-2:]]
        scores = {
            "ma": ma_score(
                close=close,
                fast=needed["fast_sma"],
                slow=needed["slow_sma"],
                earlier_slow=needed["earlier_slow_sma"],
            ),
            "macd": macd_score(
                histogram=needed["histogram"], previous=needed["previous_histogram"]
            ),
            "dmi": dmi_score(
                plus=needed["plus_di"],
                minus=needed["minus_di"],
                adx=needed["adx"],
                adx_trend=self.params.adx_trend,
            ),
            "ichimoku": ichimoku_score(
                close=close,
                senkou_a=needed["senkou_a"],
                senkou_b=needed["senkou_b"],
                tenkan=needed["tenkan"],
                kijun=needed["kijun"],
            ),
            "dow": dow_score(highs, lows),
        }
        metadata = {
            "adx": needed["adx"],
            "fast_sma": needed["fast_sma"],
            "slow_sma": needed["slow_sma"],
            "components": scores,
            "key_levels": split_levels([*highs[-1:], *lows[-1:]], close),
        }
        return scores, metadata

    def _reasons(
        self, scores: Mapping[str, float], direction: int, strength: float, adx: float
    ) -> list[Reason]:
        """Một lý do cho mỗi thành phần có tín hiệu."""
        reasons = [
            Reason(
                code=f"TREND_{name.upper()}_{'UP' if scores[name] > 0 else 'DOWN'}",
                text=(
                    f"{_NAMES[name]} nghiêng về {'tăng' if scores[name] > 0 else 'giảm'} "
                    f"({scores[name]:+.2f})"
                ),
                values={"score": scores[name]},
            )
            for name in COMPONENTS
            if scores[name] != 0
        ]
        if direction == 0 and strength > 0:
            reasons.append(
                Reason(
                    code="TREND_FLAT",
                    text=f"Không có xu hướng rõ và ADX thấp ({adx:.0f}): đi ngang",
                    values={"adx": adx},
                )
            )
        return reasons

    def _signal(
        self,
        ctx: AnalysisContext,
        horizon: str,
        direction: Direction,
        strength: float,
        confidence: float,
        *,
        rationale: Sequence[Reason] = (),
        metadata: Mapping[str, Any] | None = None,
    ) -> Signal:
        return Signal(
            symbol=ctx.symbol,
            as_of_date=ctx.as_of,
            analyzer_id=self.id,
            analyzer_version=self.version,
            horizon=horizon,
            direction=direction,
            strength=strength,
            confidence=confidence,
            rationale=tuple(rationale),
            metadata=dict(metadata or {}),
        )
