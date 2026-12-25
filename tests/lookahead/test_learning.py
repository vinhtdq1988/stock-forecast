"""Việc học không nhìn trước tương lai và không dùng nhãn của cửa sổ còn khóa (FR-033)."""

import numpy as np
import pandas as pd

from tests.helpers.learning import day, learn, tables

HORIZONS = {"h5": 5, "h20": 20}
SIGNALS, LABELS = tables(horizons=HORIZONS)
# T là phiên 480; cửa sổ khóa là phiên 300 đến 340.
LOCKED = [(day(300), day(340))]


def state_id(signals: pd.DataFrame, labels: pd.DataFrame) -> str:
    found = learn(signals, labels, horizons=HORIZONS, locked=LOCKED).state
    assert found is not None
    return found.state_id


def scrambled(labels: pd.DataFrame, chosen: "pd.Series[bool]") -> pd.DataFrame:
    changed = labels.copy()
    swap = {"UP": "DOWN", "DOWN": "SIDEWAYS", "SIDEWAYS": "UP"}
    changed.loc[chosen, "actual"] = changed.loc[chosen, "actual"].map(swap)
    assert chosen.any()
    return changed


def test_data_after_the_cutoff_changes_nothing() -> None:
    expected = state_id(SIGNALS, LABELS)
    late = LABELS["target_date"] > day(480)

    assert state_id(SIGNALS, scrambled(LABELS, late)) == expected
    assert state_id(SIGNALS, LABELS[~late]) == expected
    after = SIGNALS["as_of_date"] > day(480)
    noisy = SIGNALS.copy()
    noisy.loc[after, "direction"] = np.where(noisy.loc[after, "direction"] == 1, -1, 1)
    assert state_id(noisy, LABELS) == expected
    assert state_id(SIGNALS[~after], LABELS) == expected


def test_labels_of_a_locked_window_change_nothing() -> None:
    touching = (LABELS["as_of_date"] <= day(340)) & (LABELS["target_date"] >= day(300))
    spilling = touching & (LABELS["as_of_date"] < day(300))  # đáo hạn vắt sang cửa sổ khóa

    assert spilling.any()
    assert state_id(SIGNALS, scrambled(LABELS, touching)) == state_id(SIGNALS, LABELS)


def test_the_check_itself_notices_an_allowed_label() -> None:
    allowed = (LABELS["as_of_date"] == day(200)) & (LABELS["symbol"] == "AAA")

    assert state_id(SIGNALS, scrambled(LABELS, allowed)) != state_id(SIGNALS, LABELS)
