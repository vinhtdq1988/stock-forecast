"""Mốc học lại và nhãn được phép dùng để học."""

from datetime import date

import numpy as np
import pandas as pd
import pytest

from stock_analysis.backtest.training import (
    TrainingSchedule,
    class_counts,
    embargo_sessions,
    label_codes,
    last_training_position,
    outside_locked,
    require_training,
)
from stock_analysis.core.errors import StockAnalysisError

SESSIONS = [day.date() for day in pd.bdate_range("2020-01-01", periods=100)]


def test_auto_embargo_is_the_longest_horizon() -> None:
    assert embargo_sessions("auto", {"h5": 5, "h20": 20}) == 20
    assert embargo_sessions(3, {"h5": 5, "h20": 20}) == 3


def test_refit_points_follow_every_refit_every_sessions_from_the_anchor() -> None:
    schedule = TrainingSchedule(SESSIONS, anchor=SESSIONS[50], refit_every=20)

    found = {position: schedule.refit_position(SESSIONS[position]) for position in range(50, 100)}

    assert found == {p: 50 + 20 * ((p - 50) // 20) for p in range(50, 100)}


def test_an_anchor_on_a_holiday_starts_at_the_next_session() -> None:
    saturday = date(2020, 1, 4)

    schedule = TrainingSchedule(SESSIONS, anchor=saturday, refit_every=5)

    assert schedule.refit_position(date(2020, 1, 6)) == schedule.position(date(2020, 1, 6))


def test_only_labels_ending_before_the_embargo_are_used() -> None:
    last = last_training_position(60, horizon_sessions=5, embargo=20)
    codes = np.zeros(100, dtype=np.int64)
    codes[last + 1 :] = 2  # những nhãn chưa được biết

    assert last == 35  # 35 + 5 <= 60 - 20
    assert class_counts(codes, last).tolist() == [36, 0, 0]


def test_missing_labels_are_not_counted() -> None:
    codes = np.array([0, 1, -1, 2, 1, -1])

    assert class_counts(codes, 4).tolist() == [1, 2, 1]
    assert class_counts(codes, -3).tolist() == [0, 0, 0]


def test_labels_are_placed_by_session() -> None:
    days = [SESSIONS[0], SESSIONS[2], SESSIONS[3]]
    labels = pd.Series(["DOWN", None, "SIDEWAYS"], dtype=object)

    codes = label_codes(labels, days, SESSIONS[:5])

    assert codes.tolist() == [2, -1, -1, 1, -1]


def test_samples_touching_a_locked_window_are_dropped() -> None:
    locked = [(date(2025, 1, 1), date(2025, 6, 30))]
    days = [date(2024, 12, 2), date(2024, 12, 20), date(2024, 12, 31), date(2025, 3, 3)]
    # Đáo hạn: trọn trong 2024; vắt sang 2025; vắt qua cả cửa sổ khóa; nằm trong cửa sổ khóa.
    targets = [date(2024, 12, 30), date(2025, 1, 20), date(2025, 7, 1), date(2025, 3, 31)]

    assert outside_locked(days, targets, locked).tolist() == [True, False, False, False]
    assert outside_locked(days, targets, []).all()
    edges = outside_locked(
        [date(2024, 12, 1), date(2025, 7, 1)], [date(2025, 1, 1), date(2025, 7, 9)], locked
    )
    assert edges.tolist() == [False, True]


def test_too_few_labels_are_reported_clearly() -> None:
    counts = np.array([10, 20, 9])

    require_training(counts, 39, symbol="AAA", refit_day=SESSIONS[0], horizon="h5")
    with pytest.raises(StockAnalysisError, match="min_train_sessions") as error:
        require_training(counts, 40, symbol="AAA", refit_day=SESSIONS[0], horizon="h5")

    assert error.value.symbol == "AAA"
    assert "39" in str(error.value)
    assert "h5" in str(error.value)
