"""Cách tổng hợp `regime_weighted`: bỏ phiếu với trọng số riêng của từng chế độ thị trường (F6.07).

Trọng số từng chế độ được học ở `backtest/regime_learning.py`. Chế độ thiếu mẫu, chưa biết chế độ
hoặc chưa học gì thì dùng trọng số chung, nên kết quả giống hệt `weighted_vote`.
"""

from collections.abc import Mapping, Sequence
from typing import Annotated, ClassVar, cast

from pydantic import Field

from stock_analysis.aggregators.weighted_vote import WeightedVote, WeightedVoteParams
from stock_analysis.core.models import Combination, Signal
from stock_analysis.core.ports import Aggregator, AggregatorExtras
from stock_analysis.core.regime import RegimeParams
from stock_analysis.registry import register_aggregator


class RegimeWeightedParams(RegimeParams):
    """`min_regime_effective` là số mẫu hiệu dụng ít nhất để một chế độ có trọng số riêng."""

    min_regime_effective: Annotated[float, Field(gt=0)] = 30.0


@register_aggregator("regime_weighted")
class RegimeWeighted:
    """Bỏ phiếu có trọng số, trọng số đổi theo chế độ thị trường (F6.07)."""

    id = "regime_weighted"
    version = "1"
    Params = RegimeWeightedParams
    needs_extras: ClassVar[bool] = True

    def __init__(self, params: RegimeWeightedParams) -> None:
        self.params = params
        self.regime_params: RegimeParams = params
        self._vote = WeightedVote(WeightedVoteParams())

    def weights_for(
        self, weights: Mapping[str, float], extras: AggregatorExtras
    ) -> Mapping[str, float]:
        """Trọng số của chế độ hiện tại, hoặc trọng số chung `weights`."""
        learned = extras.params.regime_weights if extras.params is not None else None
        if extras.regime is None or not learned:
            return weights
        return learned.get(extras.regime, weights)

    def missing(self, extras: AggregatorExtras) -> str | None:
        """Luôn dùng được, vì đã có trọng số chung làm phương án dự phòng."""
        return None

    def before_learning(self) -> Aggregator:
        """Chưa học thì chính là bỏ phiếu bằng trọng số chung."""
        return cast(Aggregator, self._vote)

    def combine(
        self,
        signals: Sequence[Signal],
        weights: Mapping[str, float],
        extras: AggregatorExtras | None = None,
    ) -> Combination:
        """`signals` cùng mã, ngày và khung."""
        return self._vote.combine(signals, self.weights_for(weights, extras or AggregatorExtras()))
