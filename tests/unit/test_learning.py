"""`skill` của từng phương pháp và trọng số học được (FR-031, FR-033)."""

import math

import numpy as np
import pytest

from stock_analysis.backtest.learning import LearnedWeights, learn_weights, method_skill
from stock_analysis.core.errors import StockAnalysisError

UP, SIDE, DOWN = 0, 1, 2
WIDE = {"shrinkage": 0.5, "bounds": (0.02, 0.6), "max_delta": 1.0}
EQUAL = {"a": 1.0, "b": 1.0, "c": 1.0}


def test_skill_matches_a_hand_calculation() -> None:
    days = np.arange(8)
    truth = np.array([UP, UP, DOWN, SIDE, UP, DOWN, UP, SIDE])
    directions = np.array([1, 1, -1, 0, 1, -1, 1, 0])

    # Nửa đầu cho q = (1/2, 1/4, 1/4). Hướng tăng: p = (7; 2,5; 2,5)/12.
    # Hướng giảm: (5; 2,5; 3,5)/11. Đi ngang: (5; 3,5; 2,5)/11.
    up = (5 / 12) ** 2 + 2 * (2.5 / 12) ** 2
    other = (5 / 11) ** 2 + (2.5 / 11) ** 2 + (7.5 / 11) ** 2
    expected = 1 - ((2 * up + 2 * other) / 4) / ((2 * 0.375 + 2 * 0.875) / 4)

    assert method_skill(days, days, truth, directions) == pytest.approx(expected, abs=1e-12)


def test_samples_still_waiting_when_scoring_starts_are_purged() -> None:
    days = np.repeat(np.arange(8), 2)
    targets = days.copy()
    targets[7] = 4  # mẫu của ngày 3 chỉ biết kết quả vào ngày chấm đầu tiên
    truth = np.array([0, 1, 2, 0, 1, 2, 0, 0, 1, 2, 0, 1, 2, 0, 1, 2])
    directions = np.array([1, 0, -1, 1, 0, -1, 1, 1, 0, -1, 1, 0, -1, 1, 0, -1])
    changed = truth.copy()
    changed[7] = 2

    found = method_skill(days, targets, truth, directions)

    assert found == method_skill(days, targets, changed, directions)
    assert found != method_skill(days, days, changed, directions)


def test_a_planted_method_has_skill_and_a_random_one_does_not() -> None:
    rng = np.random.default_rng(3)
    days = np.arange(4000)
    truth = rng.integers(0, 3, 4000)
    planted = np.where(rng.random(4000) < 0.5, 1 - truth, rng.integers(-1, 2, 4000))

    good = method_skill(days, days, truth, planted)
    coin = method_skill(days, days, truth, rng.integers(-1, 2, 4000))

    assert good is not None
    assert good > 0.1
    assert coin is not None
    assert abs(coin) < 0.01


def test_no_sample_means_no_skill() -> None:
    empty = np.array([], dtype=np.int64)

    assert method_skill(empty, empty, empty, empty) is None


def test_shrinking_towards_equal_weights_by_hand() -> None:
    found = learn_weights({"a": 0.03, "b": 0.01, "c": -0.02}, EQUAL, **WIDE)  # type: ignore[arg-type]  # dict chung cho nhiều kiểu

    # Thô (0,75; 0,25; 0), co một nửa về 1/3.
    assert found.weights == pytest.approx({"a": 13 / 24, "b": 7 / 24, "c": 4 / 24})
    assert not found.uniform


def test_the_change_limit_moves_the_rest_to_the_other_methods() -> None:
    found = learn_weights(
        {"a": 0.03, "b": 0.01, "c": -0.02},
        EQUAL,
        shrinkage=0.5,
        bounds=(0.02, 0.6),
        max_delta=0.1,
    )

    third = 1 / 3
    assert found.weights == pytest.approx({"a": third + 0.1, "b": third, "c": third - 0.1})


@pytest.mark.parametrize("seed", range(20))
def test_weights_always_sum_to_one_and_stay_inside_the_limits(seed: int) -> None:
    rng = np.random.default_rng(seed)
    names = [f"m{number}" for number in range(5)]
    parent = dict.fromkeys(names, 0.2)
    skills: dict[str, float | None] = {name: float(rng.normal(0, 0.05)) for name in names}
    skills["m0"] = 0.01

    for _ in range(4):
        found = learn_weights(skills, parent, shrinkage=0.1, bounds=(0.05, 0.4), max_delta=0.07)
        assert math.fsum(found.weights.values()) == pytest.approx(1, abs=1e-9)
        for name, weight in found.weights.items():
            assert 0.05 - 1e-9 <= weight <= 0.4 + 1e-9
            assert abs(weight - parent[name]) <= 0.07 + 1e-9
        parent = found.weights


def test_a_single_method_gets_everything() -> None:
    found = learn_weights({"a": 0.1}, {"a": 3.0}, shrinkage=0.5, bounds=(0.02, 0.6), max_delta=0.1)

    assert found.weights == {"a": 1.0}


def test_limits_that_cannot_hold_together_are_reported() -> None:
    with pytest.raises(StockAnalysisError, match="weight_bounds"):
        learn_weights(
            {"a": 0.1, "b": 0.1},
            {"a": 0.9, "b": 0.1},
            shrinkage=0.5,
            bounds=(0.02, 0.6),
            max_delta=0.1,
        )


@pytest.mark.parametrize("skill", [0.0, -0.3])
def test_no_method_beating_climatology_gives_equal_weights(skill: float) -> None:
    parent = {"a": 0.6, "b": 0.3, "c": 0.1}

    found = learn_weights(
        dict.fromkeys(parent, skill), parent, shrinkage=0.0, bounds=(0.02, 0.6), max_delta=0.01
    )

    assert found.weights == pytest.approx(dict.fromkeys(parent, 1 / 3))
    assert found == LearnedWeights(found.weights, uniform=True, kept=())


def test_a_method_without_enough_samples_keeps_its_weight() -> None:
    parent = {"a": 0.5, "b": 0.3, "c": 0.2}

    found = learn_weights(
        {"a": 0.0, "b": 0.02, "c": None}, parent, shrinkage=0.0, bounds=(0.02, 0.6), max_delta=0.1
    )

    assert found.kept == ("c",)
    assert found.weights["c"] == 0.2
    assert found.weights == pytest.approx({"a": 0.4, "b": 0.4, "c": 0.2})


def test_nothing_to_learn_from_keeps_every_weight() -> None:
    found = learn_weights({"a": None, "b": None}, {"a": 3.0, "b": 1.0}, **WIDE)  # type: ignore[arg-type]  # dict chung cho nhiều kiểu

    assert found.weights == {"a": 0.75, "b": 0.25}
    assert found.kept == ("a", "b")


def test_a_random_method_does_not_creep_up_over_many_refits() -> None:
    rng = np.random.default_rng(11)
    parent = {"coin": 0.5, "good": 0.5}
    history = [0.5]
    for _ in range(8):
        truth = rng.integers(0, 3, 1500)
        planted = np.where(rng.random(1500) < 0.5, 1 - truth, rng.integers(-1, 2, 1500))
        days = np.arange(1500)
        skills = {
            "coin": method_skill(days, days, truth, rng.integers(-1, 2, 1500)),
            "good": method_skill(days, days, truth, planted),
        }
        parent = learn_weights(
            skills, parent, shrinkage=0.5, bounds=(0.02, 0.9), max_delta=0.1
        ).weights
        history.append(parent["coin"])

    assert history[-1] < 0.35
    assert max(history) == 0.5
