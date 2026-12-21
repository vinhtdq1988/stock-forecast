"""`day_baselines` cho đúng giá trị của khối tính baseline cũ trong engine backtest (F7.03)."""

import numpy as np
import pytest

from stock_analysis.backtest import baselines
from stock_analysis.backtest.baselines import BASELINES, day_baselines
from stock_analysis.backtest.training import CLASSES

SEED = 20260101
DRAWS = 50


def legacy(counts: np.ndarray, codes: np.ndarray, position: int, ahead: int, key: str) -> dict:
    """Khối tính cũ trong `engine._symbol_rows`, giữ nguyên để so sánh."""
    usual = CLASSES[baselines.majority(counts)]
    return {
        "majority": usual,
        "buy_hold": CLASSES[baselines.buy_hold()],
        "persistence": CLASSES[baselines.persistence(codes, position, ahead)],
        "climatology": usual,
        "climatology_shares": [float(v) for v in baselines.climatology(counts)],
        "random_shares": [
            float(v) for v in baselines.random_shares(counts, draws=DRAWS, seed=SEED, key=key)
        ],
    }


CASES = [
    (np.array([10, 30, 5]), np.array([0, 1, -1, 2, 1, 1, 0, -1, 1, 2, 0, 0]), 9, 2),
    (np.array([7, 7, 7]), np.array([2, 2, 2, 2, 2, 2]), 5, 3),
    (np.array([0, 4, 0]), np.array([-1, -1, -1, -1]), 3, 1),
    (np.array([12, 3, 20]), np.array([0, 2, 2, 1, 0, -1, -1, 2]), 7, 5),
]


@pytest.mark.parametrize(("counts", "codes", "position", "ahead"), CASES)
def test_the_day_gives_the_same_values_as_the_old_block(
    counts: np.ndarray, codes: np.ndarray, position: int, ahead: int
) -> None:
    key = f"AAA|h5|{position}"
    old = legacy(counts, codes, position, ahead, key)

    found = day_baselines(counts, codes, position, ahead, draws=DRAWS, seed=SEED, key=key)

    assert found.majority == old["majority"]
    assert found.buy_hold == old["buy_hold"]
    assert found.persistence == old["persistence"]
    assert found.climatology_label == old["climatology"]
    assert list(found.climatology) == old["climatology_shares"]
    assert list(found.random) == old["random_shares"]


def test_all_five_baselines_are_named_and_the_label_baselines_have_a_label() -> None:
    found = day_baselines(
        np.array([3, 5, 2]), np.array([1, 1, 0, 2]), 3, 1, draws=DRAWS, seed=SEED, key="k"
    )

    labels = found.labels()
    assert set(labels) == set(BASELINES) - {"random"}
    assert set(labels.values()) <= set(CLASSES)
    assert sum(found.random) == pytest.approx(1.0)
    assert sum(found.climatology) == pytest.approx(1.0)
