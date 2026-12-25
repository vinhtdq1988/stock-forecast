"""Kiểm định ý nghĩa thống kê (FR-028): Holm, bootstrap cặp, hoán vị khối.

Giá trị tham chiếu của Holm tính tay; hai kiểm định còn lại kiểm bằng mô phỏng với seed cố định:
tỷ lệ dương tính giả quanh `alpha` khi không có tín hiệu, tỷ lệ phát hiện cao khi có tín hiệu.
"""

import numpy as np
import pytest

from stock_analysis.backtest.significance import (
    block_permutation_p,
    block_permutations,
    day_weights,
    holm,
    mean_difference_samples,
    paired_bootstrap_p,
)

ALPHA = 0.05


# --- holm ---------------------------------------------------------------------------------------


def test_holm_matches_the_hand_calculation() -> None:
    # Xếp tăng: 0.01, 0.03, 0.04 → nhân (3, 2, 1) = 0.03, 0.06, 0.04
    # → lấy max dồn = 0.03, 0.06, 0.06.
    assert holm([0.01, 0.04, 0.03]) == pytest.approx([0.03, 0.06, 0.06])


def test_holm_keeps_the_input_order() -> None:
    assert holm([0.5, 0.001]) == pytest.approx([0.5, 0.002])


def test_holm_adjusted_values_do_not_decrease_with_rank_and_are_capped_at_one() -> None:
    raw = [0.4, 0.02, 0.9, 0.2, 0.01]
    adjusted = holm(raw)

    ordered = [adjusted[i] for i in np.argsort(raw)]
    assert ordered == sorted(ordered)
    assert max(adjusted) <= 1.0
    assert holm([0.8, 0.9]) == [1.0, 1.0]


def test_holm_of_nothing_is_nothing() -> None:
    assert holm([]) == []


def test_holm_with_one_value_is_the_value() -> None:
    assert holm([0.03]) == [0.03]


# --- paired_bootstrap_p -------------------------------------------------------------------------


def test_the_bootstrap_p_is_one_plus_the_count_over_b_plus_one() -> None:
    # 10 mẫu, 3 mẫu có hiệu số ≤ 0 → (1 + 3) / (10 + 1).
    samples = np.array([0.5, 0.1, -0.2, 0.3, 0.0, 0.4, -0.1, 0.2, 0.6, 0.7])

    assert paired_bootstrap_p(samples) == pytest.approx(4 / 11)


def test_the_bootstrap_p_ignores_samples_that_cannot_be_computed() -> None:
    samples = np.array([0.5, np.nan, -0.2, 0.3])

    assert paired_bootstrap_p(samples) == pytest.approx(2 / 4)


def test_the_bootstrap_p_is_never_zero() -> None:
    assert paired_bootstrap_p(np.ones(99)) == pytest.approx(1 / 100)


def test_the_day_weights_are_shared_by_every_variant() -> None:
    first = day_weights(120, block=5, samples=50, seed=3)
    second = day_weights(120, block=5, samples=50, seed=3)

    assert np.array_equal(first, second)
    assert (first.sum(axis=1) == 120).all()


def _bootstrap_rate(shift: float, *, runs: int, seed: int) -> float:
    """Tỷ lệ lần chạy có p < alpha khi hiệu số theo ngày có trung bình `shift` (độ lệch chuẩn 1)."""
    generator = np.random.default_rng(seed)
    weights = day_weights(250, block=5, samples=499, seed=seed)
    hits = 0
    for _ in range(runs):
        per_day = generator.normal(shift, 1.0, size=250)
        hits += paired_bootstrap_p(mean_difference_samples(per_day, weights)) < ALPHA
    return hits / runs


def test_a_zero_difference_gives_false_positives_near_alpha() -> None:
    # 300 lần chạy: độ lệch chuẩn của tỷ lệ ≈ 0,013. Khoảng rộng vì bootstrap phân vị hơi thoáng
    # ở cỡ mẫu này; điều cần chặn là tỷ lệ lệch xa alpha (ví dụ 0,3 hoặc 0).
    rate = _bootstrap_rate(0.0, runs=300, seed=11)

    assert 0.01 <= rate <= 0.12


def test_a_clearly_positive_difference_is_detected_almost_always() -> None:
    assert _bootstrap_rate(0.5, runs=100, seed=12) >= 0.95


# --- block_permutation_p ------------------------------------------------------------------------

HORIZON = 20
BLOCK = 4 * HORIZON


def _overlapping_labels(generator: np.random.Generator, days: int, symbols: int) -> np.ndarray:
    """Nhãn h20 từ bước ngẫu nhiên: nhãn của hai ngày liền kề dùng chung 19 phiên giá."""
    steps = generator.normal(0, 1, size=(days + HORIZON, symbols))
    price = np.cumsum(steps, axis=0)
    future = price[HORIZON:] - price[:-HORIZON]
    low, high = np.quantile(future, [1 / 3, 2 / 3])
    return np.digitize(future, [low, high])


def _permutation_rate(*, signal: float, runs: int, seed: int) -> float:
    generator = np.random.default_rng(seed)
    hits = 0
    for run in range(runs):
        # 1500 ngày ≈ 19 khối dài 80: đủ nhiều khối để có nhiều hoán vị khác nhau (ở cỡ thực tế
        # của thí nghiệm là hơn 1500 ngày chung).
        actual = _overlapping_labels(generator, 1500, 3)
        guess = generator.integers(0, 3, size=actual.shape)
        keep = generator.random(actual.shape) < signal
        predicted = np.where(keep, actual, guess)
        p = block_permutation_p(
            predicted, actual, block=BLOCK, horizon=HORIZON, permutations=199, seed=run
        )
        hits += p < ALPHA
    return hits / runs


def test_random_predictions_on_overlapping_labels_give_false_positives_near_alpha() -> None:
    rate = _permutation_rate(signal=0.0, runs=200, seed=21)

    assert 0.01 <= rate <= 0.11


def test_predictions_with_a_planted_signal_are_detected() -> None:
    assert _permutation_rate(signal=0.3, runs=60, seed=22) >= 0.9


def test_every_permutation_is_a_rearrangement_of_the_days() -> None:
    mapping = block_permutations(300, block=BLOCK, permutations=25, seed=5)

    assert mapping.shape == (25, 300)
    assert all(sorted(row) == list(range(300)) for row in mapping)


def test_all_symbols_share_one_day_mapping() -> None:
    generator = np.random.default_rng(7)
    actual = _overlapping_labels(generator, 120, 2)
    predicted = generator.integers(0, 3, size=actual.shape)
    mapping = block_permutations(120, block=BLOCK, permutations=99, seed=9)

    def balanced(pred: np.ndarray, truth: np.ndarray) -> float:
        recalls = [((pred == c) & (truth == c)).sum() / (truth == c).sum() for c in range(3)]
        return float(np.mean(recalls))

    observed = balanced(predicted, actual)
    permuted = [balanced(predicted, actual[row]) for row in mapping]
    expected = (1 + sum(value >= observed for value in permuted)) / (len(mapping) + 1)

    found = block_permutation_p(
        predicted, actual, block=BLOCK, horizon=HORIZON, permutations=99, seed=9
    )

    assert found == pytest.approx(expected)


def test_a_block_shorter_than_the_horizon_is_refused() -> None:
    actual = np.zeros((50, 2), dtype=int)

    with pytest.raises(ValueError, match="khối"):
        block_permutation_p(
            actual, actual, block=HORIZON - 1, horizon=HORIZON, permutations=9, seed=1
        )


def test_the_same_seed_gives_the_same_p() -> None:
    generator = np.random.default_rng(1)
    actual = _overlapping_labels(generator, 150, 2)
    predicted = generator.integers(0, 3, size=actual.shape)

    def run(seed: int) -> float:
        return block_permutation_p(
            predicted, actual, block=BLOCK, horizon=HORIZON, permutations=99, seed=seed
        )

    assert run(4) == run(4)
