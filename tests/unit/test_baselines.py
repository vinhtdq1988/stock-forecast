"""Năm baseline tính tay. Nhãn viết bằng số: 0 tăng, 1 đi ngang, 2 giảm, -1 chưa có."""

import numpy as np
import pytest

from stock_analysis.backtest.baselines import (
    BASELINES,
    buy_hold,
    climatology,
    majority,
    persistence,
    random_shares,
)

UP, SIDE, DOWN = 0, 1, 2


def test_there_are_five_baselines() -> None:
    assert BASELINES == ("random", "majority", "persistence", "buy_hold", "climatology")


def test_majority_takes_the_most_common_class() -> None:
    assert majority(np.array([5, 3, 2])) == UP
    assert majority(np.array([2, 3, 7])) == DOWN


def test_a_tie_of_majority_prefers_sideways_then_up() -> None:
    assert majority(np.array([4, 4, 1])) == SIDE
    assert majority(np.array([4, 1, 4])) == UP


def test_buy_and_hold_is_always_up() -> None:
    assert buy_hold() == UP


def test_climatology_is_the_frequency_of_each_class() -> None:
    assert climatology(np.array([5, 3, 2])).tolist() == pytest.approx([0.5, 0.3, 0.2])


def test_persistence_repeats_the_latest_label_known_at_t() -> None:
    codes = np.array([UP, DOWN, SIDE, UP, DOWN, UP, DOWN])

    # Tại phiên 5 với khung 3, nhãn mới nhất đã biết là của phiên 2.
    assert persistence(codes, 5, 3) == SIDE


def test_persistence_does_not_use_labels_unknown_at_t() -> None:
    codes = np.array([UP, DOWN, SIDE, UP, DOWN, UP, DOWN])
    changed = codes.copy()
    changed[3:] = SIDE  # nhãn có phiên đích sau t

    assert persistence(changed, 5, 3) == persistence(codes, 5, 3)


def test_persistence_skips_missing_labels() -> None:
    codes = np.array([DOWN, -1, -1, UP, UP])

    assert persistence(codes, 4, 2) == DOWN
    assert persistence(codes, 1, 2) == SIDE  # chưa biết nhãn nào


def test_random_draws_follow_the_training_distribution() -> None:
    counts = np.array([60, 30, 10])

    shares = random_shares(counts, draws=100_000, seed=1, key="AAA|h5|2020-01-02")

    assert shares.sum() == pytest.approx(1.0)
    assert shares.tolist() == pytest.approx([0.6, 0.3, 0.1], abs=0.01)


def test_random_is_repeatable_from_the_seed_and_the_key() -> None:
    counts = np.array([6, 3, 1])

    def draw(seed: int, key: str) -> list[float]:
        return random_shares(counts, draws=200, seed=seed, key=key).tolist()

    assert draw(1, "a") == draw(1, "a")
    assert draw(1, "a") != draw(2, "a")
    assert draw(1, "a") != draw(1, "b")


def test_random_is_the_average_of_that_many_draws() -> None:
    shares = random_shares(np.array([1, 1, 1]), draws=7, seed=3, key="k")

    assert (shares * 7).tolist() == pytest.approx(np.rint(shares * 7).tolist())
