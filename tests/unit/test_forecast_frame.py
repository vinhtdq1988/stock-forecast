"""Khung dự báo dùng chung cho mọi cách tổng hợp (F6.02)."""

from typing import Any

import pytest

from stock_analysis.aggregators.frame import FRAME_VERSION, build_forecast, decide_label
from stock_analysis.aggregators.weighted_vote import WeightedVote, WeightedVoteParams
from stock_analysis.core.learned import Calibration
from stock_analysis.core.models import Forecast, LabelRule, Signal
from tests.helpers.signals import AS_OF, signal

WEIGHTS = {"a": 1.0, "b": 1.0, "c": 1.0}
MIN_SIGNALS, P_MIN, AGREEMENT_MIN = 2, 0.40, 0.40


def forecast(
    signals: list[Signal], weights: dict[str, float] = WEIGHTS, **changes: Any
) -> Forecast:
    settings = {"min_signals": MIN_SIGNALS, "p_min": P_MIN, "agreement_min": AGREEMENT_MIN}
    combination = WeightedVote(WeightedVoteParams()).combine(signals, weights)
    return build_forecast(
        signals,
        combination,
        symbol="MBB",
        as_of=AS_OF,
        horizon="h5",
        weights=weights,
        aggregator_id="weighted_vote",
        label_rule=LabelRule(method="atr", horizon_sessions=5, thr=0.02),
        ref_close=20_000.0,
        data_cutoff=AS_OF,
        **{**settings, **changes},
    )


def top(result: Forecast) -> float:
    return max(result.p_up, result.p_side, result.p_down)


AGREEING = [signal("a", 1, 0.8, 1.0), signal("b", 1, 0.8, 1.0), signal("c")]


def test_the_frame_has_a_version() -> None:
    assert FRAME_VERSION == "forecast_frame@1"


DECISION_CASES = [
    AGREEING,
    [signal("a", 1, 1.0, 1.0), signal("b", -1, 0.9, 1.0), signal("c", 0, 0.8, 1.0)],
    [signal("a", 1, 0.8, 1.0), signal("b", -1, 0.8, 1.0)],
    [signal("a", 1, 0.8, 1.0)],
    [signal("a"), signal("b")],
    [],
]


@pytest.mark.parametrize("signals", DECISION_CASES)
@pytest.mark.parametrize("settings", [{}, {"p_min": 0.95}, {"min_signals": 3}])
def test_decide_label_matches_build_forecast(
    signals: list[Signal], settings: dict[str, Any]
) -> None:
    rules = {"min_signals": MIN_SIGNALS, "p_min": P_MIN, "agreement_min": AGREEMENT_MIN, **settings}
    combination = WeightedVote(WeightedVoteParams()).combine(signals, WEIGHTS)

    decision = decide_label(signals, combination, **rules)
    result = forecast(signals, **settings)

    assert decision.label == result.label
    assert decision.uncertain == result.uncertain
    assert decision.confidence == result.confidence
    assert decision.agreement == result.agreement


def test_a_certain_forecast_takes_the_highest_point() -> None:
    result = forecast(AGREEING)

    assert result.label == "UP"
    assert not result.uncertain
    assert result.agreement == pytest.approx(1.0)
    assert result.confidence == pytest.approx(result.p_up)
    assert result.confidence >= P_MIN


def test_strong_conflict_is_uncertain_but_keeps_the_highest_class() -> None:
    signals = [signal("a", 1, 1.0, 1.0), signal("b", -1, 0.9, 1.0), signal("c", 0, 0.8, 1.0)]

    result = forecast(signals)

    assert result.uncertain
    assert result.label == "UP"
    assert result.p_up == pytest.approx(top(result))
    assert result.confidence == pytest.approx(P_MIN if result.p_up > P_MIN else result.p_up)


def test_a_tie_is_sideways_and_uncertain() -> None:
    result = forecast([signal("a", 1, 0.8, 1.0), signal("b", -1, 0.8, 1.0)])

    assert result.p_up == pytest.approx(result.p_down)
    assert (result.label, result.uncertain) == ("SIDEWAYS", True)
    assert result.confidence == pytest.approx(min(top(result), P_MIN))


@pytest.mark.parametrize("signals", [[], [signal("a", 1, 0.8, 1.0)]])
def test_missing_signals_are_not_an_error(signals: list[Signal]) -> None:
    result = forecast(signals)

    assert result.uncertain
    assert result.confidence <= P_MIN


@pytest.mark.parametrize(("direction", "label"), [(1, "UP"), (0, "SIDEWAYS")])
def test_a_single_opinion_is_uncertain(direction: int, label: str) -> None:
    signals = [signal("a", direction, 1.0, 1.0), signal("b"), signal("c")]  # type: ignore[arg-type]  # hướng do test tham số hóa

    result = forecast(signals)

    assert (result.label, result.uncertain) == (label, True)
    assert result.confidence == pytest.approx(P_MIN)
    assert top(result) == pytest.approx(1.0)  # điểm từng lớp không đổi


def test_an_analyzer_with_zero_weight_is_not_counted() -> None:
    signals = [signal("a", 1, 1.0, 1.0), signal("b", 1, 1.0, 1.0)]

    assert not forecast(signals).uncertain
    assert forecast(signals, {**WEIGHTS, "b": 0.0}).uncertain


def test_a_low_top_point_is_uncertain() -> None:
    result = forecast(AGREEING, p_min=0.95)

    assert result.uncertain
    assert result.confidence == pytest.approx(top(result))


def test_an_empty_signal_does_not_lower_agreement() -> None:
    assert forecast(AGREEING).agreement == forecast(AGREEING[:2]).agreement


@pytest.mark.parametrize(
    "signals",
    [
        AGREEING,
        [signal("a", 1, 1.0, 1.0), signal("b", -1, 0.9, 1.0), signal("c", 0, 0.8, 1.0)],
        [signal("a", 1, 0.8, 1.0), signal("b", -1, 0.8, 1.0)],
        [signal("a"), signal("b")],
    ],
)
def test_contributions_add_up_to_the_point_of_the_chosen_class(signals: list[Signal]) -> None:
    result = forecast(signals)
    chosen = {"UP": result.p_up, "SIDEWAYS": result.p_side, "DOWN": result.p_down}[result.label]
    total = sum(item.effective_contribution for item in result.contributions)

    assert [item.analyzer_id for item in result.contributions] == [s.analyzer_id for s in signals]
    expected = chosen if any(not s.is_empty for s in signals) else 0.0
    assert total == pytest.approx(expected)


def test_calibration_is_applied_before_the_label_is_chosen() -> None:
    raw = forecast(AGREEING)
    result = forecast(
        AGREEING,
        calibration=Calibration(temperature=1.0, bias_down=5.0),
        learned_state_version="state",
    )

    assert (raw.label, raw.calibrated) == ("UP", False)
    assert result.label == "DOWN"  # nhãn đổi vì độ lệch của lớp giảm
    assert result.p_down == pytest.approx(top(result))
    assert (result.calibrated, result.learned_state_version) == (True, "state")
    assert result.confidence == pytest.approx(result.p_down)


def test_without_a_calibration_nothing_changes() -> None:
    assert forecast(AGREEING, calibration=None, learned_state_version=None) == forecast(AGREEING)
    assert not forecast(AGREEING, learned_state_version="state").calibrated


def test_contributions_keep_the_configured_weight_and_direction() -> None:
    result = forecast(AGREEING, {"a": 2.0, "b": 1.0, "c": 1.0})

    assert [(c.weight, c.direction) for c in result.contributions] == [(2, 1), (1, 1), (1, 0)]
    first, second, third = (c.effective_contribution for c in result.contributions)
    assert first == pytest.approx(2 * second)
    assert third == 0
