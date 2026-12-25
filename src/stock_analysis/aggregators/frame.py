"""Khung dự báo dùng chung cho mọi cách tổng hợp (F6.02).

Đổi cách tính nhãn, đồng thuận, “không chắc chắn” hoặc đóng góp thì tăng `FRAME_VERSION`.
"""

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date

from stock_analysis.core.learned import Calibration, apply_calibration
from stock_analysis.core.models import (
    Combination,
    Contribution,
    Forecast,
    ForecastLabel,
    KeyLevels,
    LabelRule,
    Signal,
)

FRAME_VERSION = "forecast_frame@1"

THIRD = 1 / 3
# Hai điểm lệch nhau không quá mức này là bằng nhau.
_TIE = 1e-12
_LABELS: tuple[ForecastLabel, ...] = ("UP", "SIDEWAYS", "DOWN")
# Vị trí của mỗi hướng trong vector (tăng, đi ngang, giảm).
_CLASS_OF = {1: 0, 0: 1, -1: 2}


def signal_probs(signal: Signal) -> tuple[float, float, float]:
    """Vector điểm (tăng, đi ngang, giảm) của một tín hiệu (F6.03 bước 1)."""
    if signal.probs is not None:
        return signal.probs.up, signal.probs.side, signal.probs.down
    chosen = THIRD + (1 - THIRD) * signal.strength * signal.confidence
    other = (1 - chosen) / 2
    probs = [other, other, other]
    probs[_CLASS_OF[signal.direction]] = chosen
    return probs[0], probs[1], probs[2]


def agreement_of(signals: Sequence[Signal], weights: Mapping[str, float]) -> float:
    """1 trừ entropy chuẩn hóa của hướng, tính theo trọng số hiệu dụng. Không ai có ý kiến là 0."""
    by_direction = {1: 0.0, 0: 0.0, -1: 0.0}
    for signal in signals:
        by_direction[signal.direction] += weights.get(signal.analyzer_id, 0.0)
    total = sum(by_direction.values())
    if total <= 0:
        return 0.0
    entropy = -sum(
        (value / total) * math.log(value / total) for value in by_direction.values() if value > 0
    )
    return min(max(1 - entropy / math.log(3), 0.0), 1.0)


def _contributions(
    signals: Sequence[Signal],
    effective: Mapping[str, float],
    weights: Mapping[str, float],
    chosen: int,
    point: float,
) -> tuple[Contribution, ...]:
    """Chia điểm của lớp được chọn theo phần mỗi phương pháp đóng vào lớp đó."""
    parts = [effective.get(s.analyzer_id, 0.0) * signal_probs(s)[chosen] for s in signals]
    total = sum(parts)
    return tuple(
        Contribution(
            analyzer_id=signal.analyzer_id,
            weight=weights[signal.analyzer_id],
            direction=signal.direction,
            effective_contribution=point * part / total if total > 0 else 0.0,
        )
        for signal, part in zip(signals, parts, strict=True)
    )


@dataclass(frozen=True)
class LabelDecision:
    """Phần quyết định nhãn của một dự báo: không cần `Forecast` đầy đủ.

    `chosen` là vị trí của nhãn trong (tăng, đi ngang, giảm).
    """

    label: ForecastLabel
    uncertain: bool
    confidence: float
    agreement: float
    chosen: int


def decide_label(
    signals: Sequence[Signal],
    combination: Combination,
    *,
    min_signals: int,
    p_min: float,
    agreement_min: float,
) -> LabelDecision:
    """Nhãn, “không chắc chắn”, độ tin cậy và mức đồng thuận (F6.02). Dùng chung cho
    `build_forecast` và ablation."""
    points = (combination.p_up, combination.p_side, combination.p_down)
    top = max(points)
    winners = [label for label, point in zip(_LABELS, points, strict=True) if top - point <= _TIE]
    tie = len(winners) > 1
    label: ForecastLabel = "SIDEWAYS" if tie else winners[0]
    agreement = agreement_of(signals, combination.weights)
    informative = sum(1 for s in signals if combination.weights.get(s.analyzer_id, 0.0) > 0)
    uncertain = tie or informative < min_signals or top < p_min or agreement < agreement_min
    return LabelDecision(
        label=label,
        uncertain=uncertain,
        confidence=min(top, p_min) if uncertain else top,
        agreement=agreement,
        chosen=_LABELS.index(label),
    )


def calibrated(combination: Combination, calibration: Calibration) -> Combination:
    """`combination` với ba điểm đã hiệu chỉnh; trọng số hiệu dụng giữ nguyên."""
    up, side, down = apply_calibration(
        (combination.p_up, combination.p_side, combination.p_down), calibration
    )
    return Combination(p_up=up, p_side=side, p_down=down, weights=combination.weights)


def build_forecast(
    signals: Sequence[Signal],
    combination: Combination,
    *,
    symbol: str,
    as_of: date,
    horizon: str,
    weights: Mapping[str, float],
    aggregator_id: str,
    label_rule: LabelRule,
    ref_close: float,
    data_cutoff: date,
    min_signals: int,
    p_min: float,
    agreement_min: float,
    key_levels: KeyLevels | None = None,
    calibration: Calibration | None = None,
    learned_state_version: str | None = None,
) -> Forecast:
    """`signals` và `combination` cùng nói về một mã, một ngày và một khung.

    `weights` là trọng số cấu hình hoặc trọng số đã học; trọng số hiệu dụng nằm trong
    `combination`. `calibration` được áp trước khi chọn nhãn, nên nhãn có thể đổi.
    """
    if calibration is not None:
        combination = calibrated(combination, calibration)
    points = (combination.p_up, combination.p_side, combination.p_down)
    decision = decide_label(
        signals, combination, min_signals=min_signals, p_min=p_min, agreement_min=agreement_min
    )

    return Forecast(
        symbol=symbol,
        as_of_date=as_of,
        horizon=horizon,
        p_up=combination.p_up,
        p_side=combination.p_side,
        p_down=combination.p_down,
        label=decision.label,
        uncertain=decision.uncertain,
        confidence=decision.confidence,
        agreement=decision.agreement,
        key_levels=key_levels or KeyLevels(),
        contributions=_contributions(
            signals, combination.weights, weights, decision.chosen, points[decision.chosen]
        ),
        aggregator_id=aggregator_id,
        label_rule=label_rule,
        ref_close=ref_close,
        data_cutoff=data_cutoff,
        calibrated=calibration is not None,
        learned_state_version=learned_state_version,
    )
