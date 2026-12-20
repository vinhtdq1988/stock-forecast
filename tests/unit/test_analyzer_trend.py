"""Phương pháp xu hướng (F5.02)."""

from typing import Any

import pytest
from pydantic import ValidationError

from stock_analysis.analyzers.trend import TrendAnalyzer, combine_components, judge
from stock_analysis.analyzers.trend_components import (
    dmi_score,
    dow_score,
    ichimoku_score,
    ma_score,
    macd_score,
)
from stock_analysis.config.schema import ComponentWeights, TrendParams
from tests.helpers.analysis import context_at
from tests.helpers.bars import constant_price, falling, rising, sideways
from tests.helpers.indicators import load_builtin_plugins

load_builtin_plugins()

PARAMS = TrendParams()


def by_horizon(bars: Any, params: TrendParams = PARAMS) -> dict[str, Any]:
    return {s.horizon: s for s in TrendAnalyzer(params).analyze(context_at(bars))}


@pytest.mark.parametrize(("series", "expected"), [(rising, 1), (falling, -1)])
def test_a_steady_trend_gives_its_direction(series: Any, expected: int) -> None:
    signals = by_horizon(series(300))

    for signal in signals.values():
        assert signal.direction == expected
        assert signal.strength >= 0.5
        assert signal.confidence > 0.5
        assert signal.rationale


def test_a_flat_market_with_low_adx_is_a_sideways_opinion() -> None:
    signals = by_horizon(constant_price(200))

    for signal in signals.values():
        assert signal.metadata["adx"] < PARAMS.adx_flat
        assert (signal.direction, signal.strength, signal.confidence) == (0, 1.0, 1.0)
        assert [reason.code for reason in signal.rationale] == ["TREND_FLAT"]


def test_a_noisy_sideways_market_can_be_called_sideways() -> None:
    bars = sideways(300)
    found = [by_horizon(bars.iloc[:end])["h5"] for end in range(100, 300)]

    flat = [s for s in found if s.direction == 0 and s.strength > 0]

    assert flat
    assert all(s.metadata["adx"] < PARAMS.adx_flat for s in flat)


def test_no_direction_with_high_adx_is_no_opinion() -> None:
    assert judge(0.1, 0.5, 30.0, PARAMS) == (0, 0.0, 0.0)


@pytest.mark.parametrize(
    ("score", "agreement", "adx", "expected"),
    [
        (0.6, 0.75, 30.0, (1, 0.6, 0.875)),
        (-0.6, 0.75, 30.0, (-1, 0.6, 0.875)),
        (0.1, 1.0, 15.0, (0, 0.5, 0.4)),
        (0.2, 1.0, 25.0, (1, 0.2, 1.0)),
    ],
)
def test_strength_and_confidence_by_hand(
    score: float, agreement: float, adx: float, expected: tuple[int, float, float]
) -> None:
    direction, strength, confidence = judge(score, agreement, adx, PARAMS)

    assert direction == expected[0]
    assert strength == pytest.approx(expected[1])
    assert confidence == pytest.approx(expected[2])


def test_each_horizon_uses_its_own_weights() -> None:
    scores = {"ma": 1.0, "macd": -1.0, "dmi": 0.5, "ichimoku": 1.0, "dow": 1.0}

    h5 = combine_components(scores, PARAMS.component_weights["h5"])
    h20 = combine_components(scores, PARAMS.component_weights["h20"])
    equal = combine_components(scores, None)

    # h5: (1 − 2 + 0,5 + 1 + 1) / 6; h20: (2 − 1 + 0,5 + 1 + 2) / 7.
    assert h5 == pytest.approx((1.5 / 6, 1.5 / 5.5))
    assert h20 == pytest.approx((4.5 / 7, 4.5 / 6.5))
    assert equal == pytest.approx((2.5 / 5, 2.5 / 4.5))


def test_components_that_say_nothing_give_no_agreement() -> None:
    scores = dict.fromkeys(("ma", "macd", "dmi", "ichimoku", "dow"), 0.0)

    assert combine_components(scores, None) == (0.0, 0.0)


def test_a_weight_of_zero_removes_a_component() -> None:
    weights = ComponentWeights(ma=1, macd=0, dmi=0, ichimoku=0, dow=0)
    scores = {"ma": 1.0, "macd": -1.0, "dmi": -1.0, "ichimoku": -1.0, "dow": -1.0}

    assert combine_components(scores, weights) == pytest.approx((1.0, 1.0))


def test_the_five_components_by_hand() -> None:
    assert ma_score(close=11, fast=10, slow=9, earlier_slow=8) == 1.0
    assert ma_score(close=8, fast=10, slow=9, earlier_slow=9) == pytest.approx(0.0)
    assert macd_score(histogram=0.5, previous=0.7) == 0.0
    assert dmi_score(plus=30, minus=10, adx=12.5, adx_trend=25) == 0.5
    assert dmi_score(plus=10, minus=30, adx=40, adx_trend=25) == -1.0
    assert ichimoku_score(close=12, senkou_a=10, senkou_b=11, tenkan=5, kijun=6) == 0.0
    assert ichimoku_score(close=10.5, senkou_a=10, senkou_b=11, tenkan=7, kijun=6) == 0.5
    assert dow_score([10, 12], [5, 7]) == 1.0
    assert dow_score([12, 10], [7, 5]) == -1.0
    assert dow_score([10, 12], [7, 5]) == 0.0
    assert dow_score([10], [5, 7]) == 0.0


def test_adx_flat_must_be_below_adx_trend() -> None:
    with pytest.raises(ValidationError, match="adx_flat"):
        TrendParams(adx_flat=25, adx_trend=25)
