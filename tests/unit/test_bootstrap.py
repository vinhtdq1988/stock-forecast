"""Block bootstrap theo ngày và số mẫu hiệu dụng (R9)."""

import numpy as np
import pytest

from stock_analysis.backtest.bootstrap import (
    block_weights,
    effective_sample_size,
    interval,
    window_weights,
)


def test_every_sample_draws_as_many_days_as_there_are() -> None:
    weights = block_weights(100, block=20, samples=50, seed=1)

    assert weights.shape == (50, 100)
    assert set(weights.sum(axis=1)) == {100.0}


def test_days_are_drawn_in_blocks_of_consecutive_days() -> None:
    # Một khối dài đúng bằng cả chuỗi (xoay vòng) lấy mỗi ngày đúng một lần.
    weights = block_weights(12, block=12, samples=5, seed=3)

    assert np.array_equal(weights, np.ones((5, 12)))


def test_a_block_longer_than_the_series_is_shortened() -> None:
    assert np.array_equal(block_weights(4, block=80, samples=2, seed=1), np.ones((2, 4)))


def test_the_seed_makes_it_repeatable() -> None:
    first = block_weights(60, block=5, samples=10, seed=7)

    assert np.array_equal(first, block_weights(60, block=5, samples=10, seed=7))
    assert not np.array_equal(first, block_weights(60, block=5, samples=10, seed=8))


def test_the_interval_takes_the_middle_share_of_the_samples() -> None:
    assert interval(np.arange(101.0), 0.95) == pytest.approx([2.5, 97.5])
    assert interval(np.array([np.nan, 1.0, 3.0]), 0.5) == pytest.approx([1.5, 2.5])
    assert interval(np.array([np.nan]), 0.95) is None


def test_the_effective_sample_size_is_p_times_one_minus_p_over_the_variance() -> None:
    samples = np.array([0.4, 0.6, 0.4, 0.6])

    assert effective_sample_size(0.5, samples) == pytest.approx(0.25 / 0.01)
    assert effective_sample_size(0.5, np.array([0.5, 0.5])) is None
    assert effective_sample_size(float("nan"), samples) is None


def width(series: np.ndarray, *, block: int) -> float:
    weights = block_weights(len(series), block=block, samples=2000, seed=1)
    found = interval(weights @ series / len(series), 0.95)
    assert found is not None
    return found[1] - found[0]


def test_a_strongly_dependent_series_has_a_wider_interval_than_an_independent_one() -> None:
    generator = np.random.default_rng(5)
    independent = generator.integers(0, 2, 800).astype(float)
    dependent = np.repeat(generator.integers(0, 2, 20), 40).astype(float)

    assert width(dependent, block=40) > 2 * width(independent, block=40)


# --- cửa sổ: mỗi mẫu có đúng `window` ngày (scorecard, F11.01) -------------------------------


def test_every_window_sample_draws_exactly_window_days() -> None:
    weights = window_weights(300, 60, block=20, samples=40, seed=1)

    assert weights.shape == (40, 300)
    assert set(weights.sum(axis=1)) == {60.0}


def test_a_block_as_long_as_the_window_gives_one_run_of_consecutive_days() -> None:
    weights = window_weights(50, 10, block=10, samples=30, seed=2)

    assert set(np.unique(weights)) == {0.0, 1.0}
    for row in weights:
        days = np.flatnonzero(row)
        gaps = np.diff(np.concatenate([days, [days[0] + 50]]))  # xoay vòng ở cuối chuỗi
        assert sorted(gaps)[:-1] == [1] * 9


def test_the_same_seed_gives_the_same_samples_and_another_seed_differs() -> None:
    first = window_weights(200, 60, block=20, samples=25, seed=7)

    assert np.array_equal(first, window_weights(200, 60, block=20, samples=25, seed=7))
    assert not np.array_equal(first, window_weights(200, 60, block=20, samples=25, seed=8))


def test_a_window_longer_than_the_history_is_an_error_that_names_both() -> None:
    with pytest.raises(ValueError, match=r"250.*100"):
        window_weights(100, 250, block=20, samples=10, seed=1)


def test_a_window_equal_to_the_history_is_allowed() -> None:
    assert set(window_weights(40, 40, block=8, samples=5, seed=1).sum(axis=1)) == {40.0}


def test_a_window_needs_at_least_one_day() -> None:
    with pytest.raises(ValueError, match="window"):
        window_weights(100, 0, block=20, samples=10, seed=1)
