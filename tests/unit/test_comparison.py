"""So cặp champion và challenger bằng Brier (spec 003, US1)."""

import tracemalloc
from collections.abc import Sequence
from datetime import date

import numpy as np
import pandas as pd
import pytest

from stock_analysis.backtest.bootstrap import block_weights
from stock_analysis.backtest.comparison import (
    block_means,
    compare,
    pair_improvements,
    samples_needed,
    threshold_for,
    with_brier,
)

DAYS = [day.date() for day in pd.bdate_range("2024-01-01", periods=120)]


def frame(briers: Sequence[float], *, symbol: str = "AAA", horizon: str = "h5") -> pd.DataFrame:
    return pd.DataFrame(
        {
            "symbol": symbol,
            "horizon": horizon,
            "as_of_date": DAYS[: len(briers)],
            "brier": briers,
        }
    )


def run(champion: pd.DataFrame, challenger: pd.DataFrame, **changes):
    arguments = {
        "horizons": {"h5": 5},
        "threshold": 0.05,
        "samples": 400,
        "seed": 7,
        "confidence": 0.95,
    }
    return compare(champion, challenger, **{**arguments, **changes})


def test_brier_matches_the_hand_calculation() -> None:
    rows = pd.DataFrame(
        {
            "symbol": ["AAA", "AAA"],
            "horizon": ["h5", "h5"],
            "as_of_date": DAYS[:2],
            "p_up": [0.6, 0.5],
            "p_side": [0.3, 0.3],
            "p_down": [0.1, 0.2],
            "actual": ["UP", None],
        }
    )

    found = with_brier(rows)

    # (0,6 − 1)² + 0,3² + 0,1² = 0,26; dòng chưa có nhãn bị bỏ.
    assert found["brier"].tolist() == pytest.approx([0.26])


def test_only_the_same_symbol_day_and_horizon_are_paired() -> None:
    champion = pd.concat([frame([0.6, 0.5, 0.4]), frame([0.9], symbol="BBB")])
    challenger = pd.concat([frame([0.5, 0.2]), frame([0.1], horizon="h20")])

    pairs = pair_improvements(champion, challenger)

    assert pairs["as_of_date"].tolist() == DAYS[:2]
    assert pairs["improvement"].tolist() == pytest.approx([0.1, 0.3])
    assert run(champion, challenger)["h5"].improvement == pytest.approx(0.2)


def test_days_up_to_the_registration_are_not_counted() -> None:
    champion, challenger = frame([0.5] * 10), frame([0.4] * 10)

    pairs = pair_improvements(champion, challenger, after=DAYS[3])

    assert pairs["as_of_date"].tolist() == DAYS[4:10]


def test_the_threshold_tightens_as_variants_are_added() -> None:
    found = [threshold_for(0.05, variants=n, horizons=2) for n in (1, 2, 10)]

    assert found == pytest.approx([0.025, 0.0125, 0.0025])
    assert [samples_needed(value, at_least=1000) for value in found] == [1000, 1600, 8000]


def test_a_better_challenger_is_significant_and_an_equal_one_is_not() -> None:
    noise = np.random.default_rng(1).normal(0, 0.05, (2, 120))
    champion = frame(0.6 + noise[0])

    better = run(champion, frame(0.5 + noise[1]))["h5"]
    equal = run(champion, frame(0.6 + noise[1]))["h5"]

    assert better.p is not None
    assert better.ci is not None
    assert better.significant
    assert better.ci[0] > 0
    assert not equal.significant


def test_the_number_of_samples_follows_the_threshold() -> None:
    found = run(frame([0.5] * 30), frame([0.4] * 30), threshold=0.001)["h5"]

    assert found.samples == 20_000


def test_block_length_is_the_horizon_times_the_multiple() -> None:
    champion, challenger = frame([0.5] * 30), frame([0.4] * 30)

    assert run(champion, challenger)["h5"].block == 5
    assert run(champion, challenger, block_multiple=4)["h5"].block == 20


@pytest.mark.parametrize(("n_days", "block"), [(1, 5), (7, 5), (60, 20), (83, 5)])
def test_batches_give_the_same_samples_as_the_full_weight_table(n_days: int, block: int) -> None:
    generator = np.random.default_rng(3)
    totals, counts = generator.normal(size=n_days), generator.integers(1, 6, n_days).astype(float)
    weights = block_weights(n_days, block=block, samples=101, seed=9)
    expected = (weights @ totals) / (weights @ counts)

    for batch in (1, 10, 101, 5000):
        found = block_means(totals, counts, block=block, samples=101, seed=9, batch=batch)
        assert found == pytest.approx(expected)


def test_the_weight_table_is_never_held_in_memory() -> None:
    n_days, samples = 2000, 20_000  # cả bảng trọng số cần 320 MB
    values = np.random.default_rng(3).normal(size=n_days)
    tracemalloc.start()
    try:
        block_means(values, np.ones(n_days), block=20, samples=samples, seed=1)
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()

    assert peak < 20_000_000


def test_too_few_sessions_is_reported_not_raised() -> None:
    few = run(frame([0.5] * 10), frame([0.4] * 10), min_sessions=60)["h5"]
    none = run(frame([0.5] * 10), frame([]))["h5"]

    assert (few.enough, few.sessions, few.significant) == (False, 10, False)
    assert few.improvement == pytest.approx(0.1)
    assert (none.enough, none.sessions, none.improvement) == (False, 0, None)
    assert (none.p, none.ci) == (None, None)


def test_days_are_dates_after_pairing() -> None:
    [found] = pair_improvements(frame([0.5]), frame([0.4]))["as_of_date"]
    assert isinstance(found, date)
