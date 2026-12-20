"""Cách tổng hợp `weighted_vote` (F6.03)."""

import pytest

from stock_analysis.aggregators.weighted_vote import WeightedVote, WeightedVoteParams
from stock_analysis.core.models import Combination, Signal
from tests.helpers.signals import signal

THIRD = 1 / 3
EQUAL = {"a": 1.0, "b": 1.0, "c": 1.0, "d": 1.0}


def combine(signals: list[Signal], weights: dict[str, float] = EQUAL) -> Combination:
    return WeightedVote(WeightedVoteParams()).combine(signals, weights)


def points(result: Combination) -> tuple[float, float, float]:
    return result.p_up, result.p_side, result.p_down


THREE = [
    signal("a", 1, 0.6, 0.5),  # q = (0,5333; 0,2333; 0,2333), a = 0,3
    signal("b", 0, 0.9, 1.0),  # q = (0,0333; 0,9333; 0,0333), a = 0,9
    signal("c", -1, 1.0, 0.5),  # q = (0,1667; 0,1667; 0,6667), a = 0,5
]


def test_three_signals_by_hand() -> None:
    result = combine(THREE)

    expected = (0.273333333 / 1.7, 0.993333333 / 1.7, 0.433333333 / 1.7)
    assert points(result) == pytest.approx(expected)
    assert result.weights == pytest.approx({"a": 0.3, "b": 0.9, "c": 0.5})


def test_static_weights_scale_each_opinion() -> None:
    result = combine(THREE, {"a": 2.0, "b": 0.0, "c": 1.0})

    total = 2 * 0.3 + 0.5
    assert result.p_up == pytest.approx((0.6 * (THIRD + 0.2) + 0.5 / 6) / total)
    assert result.weights == pytest.approx({"a": 0.6, "b": 0.0, "c": 0.5})


def test_an_analyzer_with_zero_weight_changes_nothing() -> None:
    extra = signal("d", -1, 1.0, 1.0)

    with_it = combine([*THREE, extra], {**EQUAL, "d": 0.0})

    assert points(with_it) == pytest.approx(points(combine(THREE)))


@pytest.mark.parametrize(("strength", "confidence"), [(0.0, 1.0), (1.0, 0.0)])
def test_an_empty_signal_does_not_dilute_the_result(strength: float, confidence: float) -> None:
    opinion = signal("a", 1, 0.5, 0.5, probs=(0.8, 0.1, 0.1))

    result = combine([opinion, signal("d", -1, strength, confidence)])

    assert points(result) == pytest.approx((0.8, 0.1, 0.1))
    assert result.weights["d"] == 0


def test_probabilities_given_by_the_analyzer_are_used_as_they_are() -> None:
    result = combine([signal("a", 1, 0.1, 0.1, probs=(0.8, 0.1, 0.1))])

    assert points(result) == pytest.approx((0.8, 0.1, 0.1))
    assert result.weights == pytest.approx({"a": 0.7})


@pytest.mark.parametrize("signals", [[], [signal("a"), signal("b"), signal("c")]])
def test_no_information_gives_equal_points(signals: list[Signal]) -> None:
    result = combine(signals)

    assert points(result) == pytest.approx((THIRD, THIRD, THIRD))
    assert all(weight == 0 for weight in result.weights.values())


def test_every_analyzer_needs_a_weight() -> None:
    with pytest.raises(KeyError):
        combine([signal("la", 1, 0.5, 0.5)])
