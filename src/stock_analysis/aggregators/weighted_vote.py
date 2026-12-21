"""Cách tổng hợp `weighted_vote`: bỏ phiếu có trọng số (F6.03).

Mỗi tín hiệu đổi thành vector điểm ba lớp. Trọng số hiệu dụng bằng trọng số cấu hình nhân
“lượng thông tin” của vector, nên tín hiệu rỗng không làm loãng kết quả.
"""

from collections.abc import Mapping, Sequence

from stock_analysis.aggregators.frame import THIRD, signal_probs
from stock_analysis.config.schema import FrozenModel
from stock_analysis.core.models import Combination, Signal
from stock_analysis.registry import register_aggregator

# Dưới mức này coi là sai số làm tròn, không phải thông tin.
_NOISE = 1e-12


class WeightedVoteParams(FrozenModel):
    """Không có tham số; trọng số lấy từ cấu hình của từng phương pháp."""


def _information(signal: Signal, probs: tuple[float, float, float]) -> float:
    """0 khi ba điểm đều nhau hoặc tín hiệu rỗng, 1 khi chắc chắn hoàn toàn."""
    if signal.is_empty:
        return 0.0
    value = (max(probs) - THIRD) / (1 - THIRD)
    return value if value > _NOISE else 0.0


@register_aggregator("weighted_vote")
class WeightedVote:
    """Cách tổng hợp bỏ phiếu có trọng số các tín hiệu thành điểm ba lớp (F6.03)."""

    id = "weighted_vote"
    version = "1"
    Params = WeightedVoteParams

    def __init__(self, params: WeightedVoteParams) -> None:
        self.params = params

    def combine(self, signals: Sequence[Signal], weights: Mapping[str, float]) -> Combination:
        """`signals` cùng mã, ngày và khung. Phương pháp nào cũng phải có trọng số."""
        effective: dict[str, float] = {}
        sums = [0.0, 0.0, 0.0]
        for signal in signals:
            probs = signal_probs(signal)
            weight = weights[signal.analyzer_id] * _information(signal, probs)
            effective[signal.analyzer_id] = weight
            sums = [total + weight * point for total, point in zip(sums, probs, strict=True)]

        total = sum(sums)
        up, side, down = (value / total for value in sums) if total > 0 else (THIRD,) * 3
        return Combination(p_up=up, p_side=side, p_down=down, weights=effective)
