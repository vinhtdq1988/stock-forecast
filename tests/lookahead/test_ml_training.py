"""Quét mọi mốc học: 0 mẫu chưa biết kết quả, 0 mẫu chạm cửa sổ khóa (spec 003, US2 tiêu chí 1)."""

from dataclasses import replace

import numpy as np

from stock_analysis.backtest.ml_training import select_rows
from tests.helpers.ml_world import EMBARGO, HORIZON, PARAMS, SESSIONS, learning_table, train_at

TABLE = learning_table(strength=1.0)
LOCKED = ((SESSIONS[500], SESSIONS[560]),)
EVERY = 20
CUTOFFS = range(320, 880, EVERY)


def test_no_sample_leaks_at_any_cutoff() -> None:
    checked = 0
    for cutoff in CUTOFFS:
        train, calibration = select_rows(
            TABLE,
            SESSIONS,
            cutoff=SESSIONS[cutoff],
            horizon_sessions=HORIZON,
            embargo=EMBARGO,
            locked=LOCKED,
            calibration_sessions=PARAMS.calibration_sessions,
        )
        used = TABLE.positions[train | calibration]
        assert used.size
        assert (used + HORIZON <= cutoff - EMBARGO).all()
        # Khoảng [ngày dự báo, ngày đáo hạn] không chạm cửa sổ khóa.
        assert not ((used + HORIZON >= 500) & (used <= 560)).any()
        assert not (train & calibration).any()
        assert TABLE.positions[train].max() + HORIZON < TABLE.positions[calibration].min()
        checked += 1
    assert checked == len(CUTOFFS)


def test_changing_everything_unknown_at_the_cutoff_changes_no_model() -> None:
    rng = np.random.default_rng(5)
    for cutoff in list(CUTOFFS)[::6]:
        hidden = TABLE.positions + HORIZON > cutoff - EMBARGO
        hidden |= (TABLE.positions + HORIZON >= 500) & (TABLE.positions <= 560)
        codes, features = TABLE.codes.copy(), TABLE.features.copy()
        codes[hidden] = rng.integers(0, 3, hidden.sum())
        features[hidden] = rng.normal(size=(hidden.sum(), features.shape[1]))
        changed = replace(TABLE, codes=codes, features=features)

        assert train_at(changed, cutoff, locked=LOCKED) == train_at(TABLE, cutoff, locked=LOCKED)


def test_the_check_notices_one_changed_label_that_is_allowed() -> None:
    codes = TABLE.codes.copy()
    position = int(np.flatnonzero(TABLE.positions == 100)[0])
    codes[position] = (codes[position] + 1) % 3

    assert train_at(replace(TABLE, codes=codes)) != train_at(TABLE)
