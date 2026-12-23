"""Phương pháp động lượng `momentum` (F5.03).

Thị trường đi ngang: quá bán thì kỳ vọng hồi, quá mua thì kỳ vọng giảm. Thị trường có xu
hướng: không đánh ngược; RSI theo hướng xu hướng là tín hiệu tiếp diễn. Phân kỳ RSI được
ghép vào sau. Hai khung dùng cùng một tín hiệu.
"""

import math
from collections.abc import Mapping, Sequence
from typing import ClassVar

from stock_analysis.analyzers.divergence import find_divergence
from stock_analysis.config.schema import MomentumParams
from stock_analysis.core.context import AnalysisContext
from stock_analysis.core.models import DataRequirements, Direction, Reason, Signal
from stock_analysis.registry import register_analyzer

Judgement = tuple[Direction, float, float]
NO_OPINION: Judgement = (0, 0.0, 0.0)


def _excesses(rsi: float, k: float, cci: float, params: MomentumParams) -> list[tuple[int, float]]:
    """Phiếu của RSI, %K và CCI: (+1 quá bán, −1 quá mua, 0) và mức vượt ngưỡng từ 0 đến 1."""

    def vote(
        value: float, low: float, high: float, floor: float, ceiling: float
    ) -> tuple[int, float]:
        if value < low:
            return 1, min((low - value) / (low - floor), 1.0)
        if value > high:
            return -1, min((value - high) / (ceiling - high), 1.0)
        return 0, 0.0

    limit = params.cci_limit
    # CCI không chặn hai đầu; vượt gấp đôi ngưỡng là mức tối đa.
    return [
        vote(rsi, params.rsi_low, params.rsi_high, 0.0, 100.0),
        vote(k, params.stoch_low, params.stoch_high, 0.0, 100.0),
        vote(cci, -limit, limit, -2 * limit, 2 * limit),
    ]


def judge_state(
    *,
    rsi: float,
    k: float,
    cci: float,
    adx: float,
    plus_di: float,
    minus_di: float,
    params: MomentumParams,
) -> Judgement:
    """Hướng, cường độ, độ tin cậy theo trạng thái thị trường, chưa xét phân kỳ."""
    votes = _excesses(rsi, k, cci, params)
    if adx < params.adx_trend:
        total = sum(direction for direction, _ in votes)
        if total == 0:
            return NO_OPINION
        direction: Direction = 1 if total > 0 else -1
        agreeing = [excess for voted, excess in votes if voted == direction]
        excess = sum(agreeing) / len(agreeing)
        strength = params.min_strength + (1 - params.min_strength) * excess
        return direction, strength, len(agreeing) / len(votes)

    trend: Direction = 1 if plus_di > minus_di else -1 if plus_di < minus_di else 0
    if trend == 0 or (rsi - 50) * trend <= 0:
        return NO_OPINION
    boundary = params.rsi_high if trend > 0 else params.rsi_low
    strength = min(abs(rsi - 50) / abs(boundary - 50), 1.0)
    # Quá mua trong xu hướng tăng (hoặc quá bán khi giảm) chỉ làm giảm độ tin cậy.
    stretched = sum(1 for voted, _ in votes if voted == -trend)
    return trend, strength, 1 - params.overextension_penalty * stretched / len(votes)


def add_divergence(state: Judgement, divergence: int, params: MomentumParams) -> Judgement:
    """Ghép phân kỳ (1, −1 hoặc 0) vào kết quả theo trạng thái."""
    direction, strength, confidence = state
    if divergence == 0:
        return state
    found: Direction = 1 if divergence > 0 else -1
    if direction == 0:
        return found, params.min_strength, params.divergence_confidence
    if direction == found:
        return direction, strength, (confidence + 1) / 2
    return NO_OPINION


_LABELS = {"rsi": "RSI", "k": "Stochastic %K", "cci": "CCI"}


def build_reasons(
    values: dict[str, float], state: Judgement, divergence: int, params: MomentumParams
) -> list[Reason]:
    """Lý do của tín hiệu. Trong thị trường đi ngang chỉ nêu chỉ báo đã vượt ngưỡng."""
    rsi, adx = values["rsi"], values["adx"]
    reasons = []
    if state[0]:
        if adx < params.adx_trend:
            condition = "quá bán" if state[0] > 0 else "quá mua"
            code = "MOMENTUM_OVERSOLD" if state[0] > 0 else "MOMENTUM_OVERBOUGHT"
            votes = _excesses(rsi, values["k"], values["cci"], params)
            crossed = [
                name for name, (voted, _) in zip(_LABELS, votes, strict=True) if voted == state[0]
            ]
            detail = ", ".join(f"{_LABELS[name]}={values[name]:.0f}" for name in crossed)
            text = f"Động lượng {condition} ({detail}) trong thị trường đi ngang (ADX={adx:.0f})"
            shown = {name: values[name] for name in crossed}
        else:
            trend = "tăng" if state[0] > 0 else "giảm"
            code = "MOMENTUM_CONTINUE_UP" if state[0] > 0 else "MOMENTUM_CONTINUE_DOWN"
            text = f"RSI={rsi:.0f} ủng hộ xu hướng {trend} (ADX={adx:.0f})"
            shown = {"rsi": rsi}
        reasons.append(Reason(code=code, text=text, values={**shown, "adx": adx}))
    if divergence:
        code = "DIVERGENCE_UP" if divergence > 0 else "DIVERGENCE_DOWN"
        kind = "dương" if divergence > 0 else "âm"
        reasons.append(Reason(code=code, text=f"Phân kỳ {kind} RSI", values={"rsi": rsi}))
    return reasons


@register_analyzer("momentum")
class MomentumAnalyzer:
    """Phương pháp động lượng: RSI, Stochastic, CCI, phân kỳ (F5.03)."""

    id = "momentum"
    # Bản 2: lý do nêu đúng chỉ báo đã vượt ngưỡng thay vì luôn nêu RSI (FR-019).
    version = "2"
    Params = MomentumParams
    # Mã lý do và hướng nó nghiêng về; mỗi mã có mẫu câu ở cả hai file `locales/*.yaml` (FR-012).
    REASON_CODES: ClassVar[Mapping[str, Direction]] = {
        "MOMENTUM_OVERSOLD": 1,
        "MOMENTUM_OVERBOUGHT": -1,
        "MOMENTUM_CONTINUE_UP": 1,
        "MOMENTUM_CONTINUE_DOWN": -1,
        "DIVERGENCE_UP": 1,
        "DIVERGENCE_DOWN": -1,
    }

    def __init__(self, params: MomentumParams) -> None:
        self.params = params
        self.requires = DataRequirements(
            indicators=("rsi", "stochastic", "cci", "adx"),
            # ADX 14 phiên cần 28 phiên.
            min_sessions=28,
        )

    def analyze(self, ctx: AnalysisContext) -> Sequence[Signal]:
        rsi = ctx.indicator("rsi")["rsi"]
        k = float(ctx.indicator("stochastic")["k"].iloc[-1])
        cci = float(ctx.indicator("cci")["cci"].iloc[-1])
        dmi = ctx.indicator("adx").iloc[-1]
        values = {
            "rsi": float(rsi.iloc[-1]),
            "k": k,
            "cci": cci,
            "adx": float(dmi["adx"]),
            "plus_di": float(dmi["plus_di"]),
            "minus_di": float(dmi["minus_di"]),
        }
        if any(math.isnan(value) for value in values.values()):
            return [self._signal(ctx, horizon, NO_OPINION, [], {}) for horizon in ctx.horizons]

        state = judge_state(**values, params=self.params)
        bars = ctx.bars
        divergence = find_divergence(
            bars["high"].to_numpy("float64"),
            bars["low"].to_numpy("float64"),
            rsi.to_numpy("float64"),
            swing_window=self.params.swing_window,
            window=self.params.divergence_window,
        )
        result = add_divergence(state, divergence, self.params)
        reasons = build_reasons(values, state, divergence, self.params) if result[0] else []
        metadata = {**values, "divergence": divergence}
        return [self._signal(ctx, horizon, result, reasons, metadata) for horizon in ctx.horizons]

    def _signal(
        self,
        ctx: AnalysisContext,
        horizon: str,
        judgement: Judgement,
        rationale: list[Reason],
        metadata: dict[str, float],
    ) -> Signal:
        direction, strength, confidence = judgement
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
            metadata=dict(metadata),
        )
