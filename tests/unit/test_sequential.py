"""CUSUM và ngưỡng của nó: ví dụ tính tay, phát hiện suy giảm, tần suất báo động giả (FR-018)."""

import numpy as np
import pytest

from stock_analysis.backtest.sequential import (
    MIN_REFERENCE_SESSIONS,
    build_sequential,
    cusum,
    mean_run_length,
)

ARL0 = 500
CHAINS = 2
PHI = 0.5  # tự tương quan của chuỗi mô phỏng


def series(paths: int, sessions: int, *, seed: int, sd: float = 0.2) -> np.ndarray:
    """Các chuỗi AR(1) trung bình 0, độ lệch chuẩn `sd`; mỗi dòng một chuỗi."""
    noise = np.random.default_rng(seed).normal(0, sd * np.sqrt(1 - PHI**2), (paths, sessions + 100))
    found = np.zeros_like(noise)
    for day in range(1, noise.shape[1]):
        found[:, day] = PHI * found[:, day - 1] + noise[:, day]
    return found[:, 100:]


def test_cusum_matches_a_hand_calculation() -> None:
    # z = (x − 1) / 2 − 0,25 = 0,75; −1,25; 0,75; 1,75. Cộng dồn, không xuống dưới 0.
    found = cusum(np.array([3.0, -1.0, 3.0, 5.0]), mean=1.0, sd=2.0, slack=0.25)

    assert found.tolist() == pytest.approx([0.75, 0.0, 0.75, 2.5])


def test_an_empty_series_gives_an_empty_result() -> None:
    assert cusum(np.array([]), mean=0.0, sd=1.0, slack=0.25).tolist() == []


def test_the_mean_run_length_matches_a_hand_calculation() -> None:
    # Dòng 1 vượt 2 ở phiên 3; dòng 2 không vượt trong 4 phiên: 7 phiên quan sát, 1 báo động.
    peaks = np.array([[0.0, 1.0, 2.0, 3.0], [0.0, 0.0, 1.0, 1.0]])

    assert mean_run_length(peaks, 2.0) == 7
    assert mean_run_length(peaks, 9.0) == float("inf")


def test_a_reference_that_is_too_short_or_constant_is_refused() -> None:
    options = {"target": 100, "block": 5, "seed": 1}

    short = series(1, MIN_REFERENCE_SESSIONS - 1, seed=1)[0]
    assert build_sequential(short, **options) is None
    assert build_sequential(np.zeros(MIN_REFERENCE_SESSIONS), **options) is None


def test_the_same_reference_and_seed_give_the_same_limit() -> None:
    values = series(1, 400, seed=2)[0]

    first, second = (build_sequential(values, target=100, block=20, seed=3) for _ in range(2))

    assert first is not None
    assert first == second
    longer = build_sequential(values, target=400, block=20, seed=3)
    assert longer is not None
    assert longer.limit > first.limit  # báo động giả càng thưa thì ngưỡng càng cao


def test_a_built_in_degradation_is_detected() -> None:
    values = series(1, 2000, seed=4)[0]
    reference = build_sequential(values, target=ARL0 * CHAINS, block=20, seed=5)
    assert reference is not None
    fresh = series(200, 250, seed=6)
    fresh[:, 50:] += 0.2  # kém đi một độ lệch chuẩn từ phiên 50

    crossed = [(reference.path(row) >= reference.limit).any() for row in fresh]

    assert np.mean(crossed) > 0.95


def test_false_alarms_of_the_whole_system_are_at_least_500_sessions_apart() -> None:
    # Hai khung là hai chuỗi, mỗi chuỗi chỉnh ở mức 1.000 phiên. Chuỗi tham chiếu dài để sai số ước
    # lượng của chính nó nhỏ; sai số còn lại được tính vào mức cho phép.
    paths, sessions = 600, 3000
    peaks = []
    for chain in range(CHAINS):
        reference = build_sequential(
            series(1, 20_000, seed=10 + chain)[0], target=ARL0 * CHAINS, block=20, seed=20 + chain
        )
        assert reference is not None
        fresh = series(paths, sessions, seed=30 + chain)
        running = np.zeros(paths)
        top = np.zeros((paths, sessions))
        for day in range(sessions):
            step = (fresh[:, day] - reference.mean) / reference.sd - reference.slack
            running = np.maximum(running + step, 0)
            top[:, day] = running / reference.limit
        peaks.append(np.maximum.accumulate(top, axis=1))

    system = mean_run_length(np.maximum(*peaks), 1.0)

    alarms = paths  # gần như mọi chuỗi 3.000 phiên đều có báo động
    tolerance = 3 * ARL0 / np.sqrt(alarms) + 0.1 * ARL0  # sai số mô phỏng và của tham chiếu
    assert system >= ARL0 - tolerance
    assert system <= 2 * ARL0  # ngưỡng không cao vô lý, nếu không sẽ chẳng bao giờ báo
