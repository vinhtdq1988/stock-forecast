"""Cách tổng hợp `regime_weighted` (spec 003, US3)."""

from typing import Any

import pytest

from stock_analysis.aggregators.regime_weighted import RegimeWeighted, RegimeWeightedParams
from stock_analysis.aggregators.weighted_vote import WeightedVote, WeightedVoteParams
from stock_analysis.core.errors import ConfigError
from stock_analysis.core.learned import LearnedParams
from stock_analysis.core.ports import AggregatorExtras
from stock_analysis.registry import default_registry
from tests.helpers.indicators import load_builtin_plugins
from tests.helpers.signals import signal

load_builtin_plugins()
COMMON = {"trend": 1.0, "quant": 1.0}
SIGNALS = [signal("trend", 1, 1.0, 1.0), signal("quant", -1, 1.0, 1.0)]
PARAMS = LearnedParams(weights=COMMON, regime_weights={"trending_up": {"trend": 0.8, "quant": 0.2}})
AGGREGATOR = RegimeWeighted(RegimeWeightedParams())
VOTE = WeightedVote(WeightedVoteParams())


def test_the_weights_of_the_current_regime_are_used() -> None:
    found = AGGREGATOR.combine(SIGNALS, COMMON, AggregatorExtras("trending_up", PARAMS))

    # Hai tín hiệu chắc chắn và ngược hướng, nên xác suất đúng bằng trọng số.
    assert (found.p_up, found.p_side, found.p_down) == pytest.approx((0.8, 0.0, 0.2))
    assert found.weights == pytest.approx({"trend": 0.8, "quant": 0.2})


@pytest.mark.parametrize(
    "extras",
    [
        None,
        AggregatorExtras("trending_up", None),
        AggregatorExtras("ranging", PARAMS),
        AggregatorExtras(None, PARAMS),
        AggregatorExtras("trending_up", LearnedParams(weights=COMMON, regime_weights={})),
    ],
)
def test_a_regime_without_its_own_weights_gives_the_common_result(
    extras: AggregatorExtras | None,
) -> None:
    assert AGGREGATOR.combine(SIGNALS, COMMON, extras) == VOTE.combine(SIGNALS, COMMON)
    assert AGGREGATOR.missing(extras or AggregatorExtras()) is None


@pytest.mark.parametrize(
    "params", [{"min_regime_effective": 0}, {"trend_sessions": 1}, {"unknown": 1}]
)
def test_wrong_params_are_refused(params: dict[str, Any]) -> None:
    with pytest.raises(ConfigError):
        default_registry.create("aggregator", "regime_weighted", params)
