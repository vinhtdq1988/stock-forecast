"""Phương pháp giá và khối lượng `volume_wyckoff` (F5.05).

Ba quy tắc cho hướng: phá vỡ Donchian kèm khối lượng, phân kỳ OBV hoặc A/D với giá, tích lũy hay
phân phối khi giá đi ngang. MFI chỉ giảm độ tin cậy. Quy tắc và mặc định ở
`specs/002-daily-evaluation-dashboard/contracts/analysis-methods.md`.
"""

import math
from collections.abc import Mapping, Sequence
from typing import Any, ClassVar

from stock_analysis.analyzers.divergence import find_divergence
from stock_analysis.config.schema import VolumeWyckoffParams
from stock_analysis.core.context import AnalysisContext
from stock_analysis.core.models import DataRequirements, Direction, Reason, Signal
from stock_analysis.registry import register_analyzer

# Một phiếu của một quy tắc: hướng, độ mạnh, độ tin cậy, mã lý do.
Vote = tuple[Direction, float, float, str]


def breakout_vote(
    *, close: float, upper: float, lower: float, ratio: float, params: VolumeWyckoffParams
) -> tuple[Vote | None, bool]:
    """Phiếu phá vỡ và cờ “phá vỡ yếu” (phá vỡ mà khối lượng không đủ)."""
    direction: Direction = 1 if close > upper else -1 if close < lower else 0
    if direction == 0:
        return None, False
    if math.isnan(ratio) or ratio < params.spike_ratio:
        return None, True
    code = "VW_BREAKOUT_VOLUME_UP" if direction > 0 else "VW_BREAKOUT_VOLUME_DOWN"
    return (direction, 1.0, params.spike_confidence, code), False


def flow_vote(
    *,
    adx: float,
    width: float,
    obv_change: float,
    ad_change: float,
    params: VolumeWyckoffParams,
) -> Vote | None:
    """Tích lũy hay phân phối khi giá đi ngang (ADX thấp và biên độ hẹp)."""
    if not (adx < params.range_adx_max and width <= params.range_width_max):
        return None
    if obv_change > 0 and ad_change > 0:
        return 1, params.min_strength, params.base_confidence, "VW_ACCUMULATION"
    if obv_change < 0 and ad_change < 0:
        return -1, params.min_strength, params.base_confidence, "VW_DISTRIBUTION"
    return None


def combine_votes(
    votes: Sequence[Vote], *, mfi: float, params: VolumeWyckoffParams
) -> tuple[Direction, float, float, bool]:
    """Hướng, độ mạnh, độ tin cậy và cờ “MFI ngược hướng”."""
    total = sum(vote[0] for vote in votes)
    if total == 0:
        return 0, 0.0, 0.0, False
    direction: Direction = 1 if total > 0 else -1
    agreeing = [vote for vote in votes if vote[0] == direction]
    strength = sum(vote[1] for vote in agreeing) / len(agreeing)
    if strength < params.min_strength:
        return 0, 0.0, 0.0, False
    confidence = max(vote[2] for vote in agreeing)
    against = (direction > 0 and mfi > params.mfi_high) or (direction < 0 and mfi < params.mfi_low)
    if against:
        confidence *= params.mfi_penalty
    return direction, strength, confidence, against


_REASON_TEXTS: Mapping[str, str] = {
    "VW_BREAKOUT_VOLUME_UP": "Giá vượt đỉnh kèm khối lượng tăng đột biến",
    "VW_BREAKOUT_VOLUME_DOWN": "Giá thủng đáy kèm khối lượng tăng đột biến",
    "VW_BREAKOUT_WEAK": "Phá vỡ nhưng thiếu khối lượng",
    "VW_DIVERGENCE_BULL": "Dòng tiền theo khối lượng phân kỳ dương với giá",
    "VW_DIVERGENCE_BEAR": "Dòng tiền theo khối lượng phân kỳ âm với giá",
    "VW_ACCUMULATION": "Giá đi ngang trong khi dòng tiền tăng, nghiêng tích lũy",
    "VW_DISTRIBUTION": "Giá đi ngang trong khi dòng tiền giảm, nghiêng phân phối",
    "VW_MFI_AGAINST": "MFI ngược hướng nên giảm độ tin cậy",
}


@register_analyzer("volume_wyckoff")
class VolumeWyckoffAnalyzer:
    """Phương pháp giá và khối lượng: phá vỡ, phân kỳ dòng tiền, tích lũy và phân phối."""

    id = "volume_wyckoff"
    version = "1"
    Params = VolumeWyckoffParams
    REASON_CODES: ClassVar[Mapping[str, Direction]] = {
        "VW_BREAKOUT_VOLUME_UP": 1,
        "VW_BREAKOUT_VOLUME_DOWN": -1,
        "VW_BREAKOUT_WEAK": 0,
        "VW_DIVERGENCE_BULL": 1,
        "VW_DIVERGENCE_BEAR": -1,
        "VW_ACCUMULATION": 1,
        "VW_DISTRIBUTION": -1,
        "VW_MFI_AGAINST": 0,
    }

    def __init__(self, params: VolumeWyckoffParams) -> None:
        self.params = params
        self.requires = DataRequirements(
            indicators=("volume_ratio", "obv", "chaikin_ad", "mfi", "donchian", "adx"),
            min_sessions=params.min_sessions,
        )

    def analyze(self, ctx: AnalysisContext) -> Sequence[Signal]:
        params = self.params
        bars = ctx.bars
        high = bars["high"].to_numpy("float64")
        low = bars["low"].to_numpy("float64")
        close = float(bars["close"].iloc[-1])
        ratio = float(
            ctx.indicator("volume_ratio", n=params.volume_avg_window)["volume_ratio"].iloc[-1]
        )
        channel = ctx.indicator("donchian", n=params.donchian_window).iloc[-1]
        upper, lower = float(channel["upper_prev"]), float(channel["lower_prev"])
        obv = ctx.indicator("obv")["obv"].to_numpy("float64")
        ad = ctx.indicator("chaikin_ad")["chaikin_ad"].to_numpy("float64")
        mfi = float(ctx.indicator("mfi")["mfi"].iloc[-1])
        adx = float(ctx.indicator("adx")["adx"].iloc[-1])

        votes: list[Vote] = []
        breakout, weak = breakout_vote(
            close=close, upper=upper, lower=lower, ratio=ratio, params=params
        )
        if breakout is not None:
            votes.append(breakout)

        found = [
            find_divergence(
                high, low, line, swing_window=params.swing_window, window=params.divergence_window
            )
            for line in (obv, ad)
        ]
        divergence = (sum(found) > 0) - (sum(found) < 0)
        if divergence:
            direction: Direction = 1 if divergence > 0 else -1
            code = "VW_DIVERGENCE_BULL" if divergence > 0 else "VW_DIVERGENCE_BEAR"
            votes.append((direction, params.min_strength, params.base_confidence, code))

        if len(obv) > params.flow_sessions and len(obv) >= params.range_window:
            bottom = float(low[-params.range_window :].min())
            width = (float(high[-params.range_window :].max()) - bottom) / bottom
            flow = flow_vote(
                adx=adx,
                width=width,
                obv_change=float(obv[-1] - obv[-1 - params.flow_sessions]),
                ad_change=float(ad[-1] - ad[-1 - params.flow_sessions]),
                params=params,
            )
            if flow is not None:
                votes.append(flow)

        direction, strength, confidence, against = combine_votes(votes, mfi=mfi, params=params)
        values: dict[str, Any] = {
            "ratio": None if math.isnan(ratio) else ratio,
            "mfi": None if math.isnan(mfi) else mfi,
            "adx": None if math.isnan(adx) else adx,
        }
        codes = [vote[3] for vote in votes if vote[0] == direction] if direction else []
        if weak:
            codes.append("VW_BREAKOUT_WEAK")
        if against:
            codes.append("VW_MFI_AGAINST")
        rationale = tuple(self._reason(code, values) for code in codes) if direction else ()
        metadata = {**values, "divergence": divergence, "weak_breakout": weak}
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
                metadata=dict(metadata),
            )
            for horizon in ctx.horizons
        ]

    def _reason(self, code: str, values: Mapping[str, Any]) -> Reason:
        shown = {name: value for name, value in values.items() if value is not None}
        return Reason(code=code, text=_REASON_TEXTS[code], values=shown)
