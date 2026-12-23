"""Phương pháp biến động và phá vỡ `volatility_breakout` (F5.04).

Giá đóng cửa vượt dải Donchian của các phiên trước thì theo hướng phá vỡ. Phá vỡ sau một đợt
“nén” (dải Bollinger rất hẹp) đáng tin hơn. Đang nén thì chưa có hướng. Hai khung dùng cùng
một tín hiệu.
"""

import math
from collections.abc import Mapping, Sequence
from typing import Any, ClassVar

import numpy as np

from stock_analysis.analyzers.levels import key_levels
from stock_analysis.config.schema import VolatilityBreakoutParams
from stock_analysis.core.context import AnalysisContext
from stock_analysis.core.models import DataRequirements, Direction, Reason, Signal
from stock_analysis.registry import register_analyzer

# Số phiên của dải Bollinger dùng để đo độ nén.
_BAND_SESSIONS = 20


def squeeze_flags(bandwidth: np.ndarray, *, window: int, percentile: float) -> np.ndarray:
    """Đúng ở phiên có độ rộng dải thuộc phần `percentile` thấp nhất của `window` phiên.

    Phiên chưa đủ `window` giá trị thì không tính là nén.
    """
    flags = np.zeros(len(bandwidth), dtype=bool)
    for position in range(window - 1, len(bandwidth)):
        recent = bandwidth[position - window + 1 : position + 1]
        if not np.isnan(recent).any():
            flags[position] = bandwidth[position] <= np.quantile(recent, percentile)
    return flags


def judge_breakout(
    *,
    close: float,
    upper: float,
    lower: float,
    atr: float,
    squeezed: bool,
    params: VolatilityBreakoutParams,
) -> tuple[Direction, float, float]:
    """`upper`, `lower` là dải Donchian đến phiên trước. `atr` bằng 0 thì không có ý kiến."""
    if math.isnan(atr) or atr <= 0:
        return 0, 0.0, 0.0
    direction: Direction = 1 if close > upper else -1 if close < lower else 0
    if direction == 0:
        return 0, 0.0, 0.0
    beyond = (close - upper if direction > 0 else lower - close) / atr
    share = min(beyond / params.breakout_atr_mult, 1.0)
    strength = params.min_strength + (1 - params.min_strength) * share
    confidence = params.squeeze_confidence if squeezed else params.base_confidence
    return direction, strength, confidence


@register_analyzer("volatility_breakout")
class VolatilityBreakoutAnalyzer:
    """Phương pháp biến động và phá vỡ: nén giá rồi vượt đỉnh hoặc đáy (F5.04)."""

    id = "volatility_breakout"
    version = "1"
    Params = VolatilityBreakoutParams
    # Mã lý do và hướng nó nghiêng về; mỗi mã có mẫu câu ở cả hai file `locales/*.yaml` (FR-012).
    REASON_CODES: ClassVar[Mapping[str, Direction]] = {"BREAKOUT_UP": 1, "BREAKOUT_DOWN": -1}

    def __init__(self, params: VolatilityBreakoutParams) -> None:
        self.params = params
        self.requires = DataRequirements(
            indicators=("bollinger", "atr", "donchian"),
            min_sessions=_BAND_SESSIONS + params.squeeze_window + params.squeeze_lookback - 1,
        )

    def analyze(self, ctx: AnalysisContext) -> Sequence[Signal]:
        bars = ctx.bars
        high = bars["high"].to_numpy("float64")
        low = bars["low"].to_numpy("float64")
        close = bars["close"].to_numpy("float64")
        bandwidth = ctx.indicator("bollinger", n=_BAND_SESSIONS)["bandwidth"].to_numpy("float64")
        atr = float(ctx.indicator("atr")["atr"].iloc[-1])
        channel = ctx.indicator("donchian").iloc[-1]
        upper, lower = float(channel["upper_prev"]), float(channel["lower_prev"])

        lookback = self.params.squeeze_lookback
        recent = bandwidth[-(self.params.squeeze_window + lookback) :]
        flags = squeeze_flags(
            recent, window=self.params.squeeze_window, percentile=self.params.squeeze_percentile
        )
        squeeze_now = bool(flags[-1]) if len(flags) else False
        squeezed_before = bool(flags[-lookback - 1 : -1].any())
        direction, strength, confidence = judge_breakout(
            close=float(close[-1]),
            upper=upper,
            lower=lower,
            atr=atr,
            squeezed=squeezed_before,
            params=self.params,
        )
        metadata: dict[str, Any] = {
            "squeeze": squeeze_now,
            "squeezed_before": squeezed_before,
            "breakout": direction,
            "key_levels": key_levels(
                high,
                low,
                close,
                upper=upper,
                lower=lower,
                swing_window=self.params.swing_window,
            ),
        }
        rationale = self._reasons(direction, upper, lower, squeezed_before)
        return [
            Signal(
                symbol=ctx.symbol,
                as_of_date=ctx.as_of,
                analyzer_id=self.id,
                analyzer_version=self.version,
                horizon=horizon,
                direction=direction,
                strength=strength,
                confidence=confidence,
                rationale=rationale,
                metadata=metadata,
            )
            for horizon in ctx.horizons
        ]

    def _reasons(
        self, direction: int, upper: float, lower: float, squeezed: bool
    ) -> tuple[Reason, ...]:
        if direction == 0:
            return ()
        level = upper if direction > 0 else lower
        code = "BREAKOUT_UP" if direction > 0 else "BREAKOUT_DOWN"
        side = "vượt đỉnh" if direction > 0 else "thủng đáy"
        after = " sau một đợt biến động bị nén" if squeezed else ""
        return (
            Reason(
                code=code,
                text=f"Giá đóng cửa {side} các phiên trước ({level:,.0f} đồng){after}",
                values={"level": level, "squeezed": squeezed},
            ),
        )
