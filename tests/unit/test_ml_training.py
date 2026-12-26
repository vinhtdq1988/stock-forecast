"""Huấn luyện mô hình xu thế tại một mốc (spec 003, US2)."""

from dataclasses import replace

import numpy as np
import pytest

from stock_analysis.backtest.metrics_probability import brier_rows
from stock_analysis.backtest.ml_training import TrainedModels, train_models
from stock_analysis.core.learned import Calibration
from stock_analysis.core.linear_model import predict
from tests.helpers.ml_world import (
    CUTOFF,
    EMBARGO,
    HORIZON,
    PARAMS,
    SESSIONS,
    learning_table,
    shuffled,
    train_at,
    training_data,
)

TABLE = learning_table()


def later_brier(found, table) -> tuple[float, float]:
    """Brier trên các ngày sau mốc: của mô hình và của việc đoán đúng tần suất chung."""
    rows = table.positions > CUTOFF
    truth = table.codes[rows]
    points = np.array([predict(found.model, row) for row in table.features[rows]])
    shares = np.bincount(table.codes[~rows], minlength=3) / (~rows).sum()
    plain = np.tile(shares, (len(truth), 1))
    return float(brier_rows(truth, points).mean()), float(brier_rows(truth, plain).mean())


def test_the_calibration_part_is_later_and_separated_by_the_horizon() -> None:
    model = train_at(TABLE).model

    assert model is not None
    last_train = SESSIONS.index(model.trained[1])
    first_calibration = SESSIONS.index(model.calibrated[0])
    # Nhãn của phần huấn luyện phải biết xong trước ngày đầu của phần hiệu chỉnh.
    assert last_train + HORIZON < first_calibration
    assert SESSIONS.index(model.calibrated[1]) == CUTOFF - EMBARGO - HORIZON


def test_the_calibration_never_makes_brier_worse_on_its_part() -> None:
    for seed in range(4):
        model = train_at(learning_table(seed=seed)).model
        assert model is not None
        assert model.metrics["brier"] <= model.metrics["brier_raw"]


def test_the_model_learns_a_planted_signal() -> None:
    ours, plain = later_brier(train_at(TABLE), TABLE)

    assert ours < plain - 0.05


def test_shuffled_labels_teach_nothing() -> None:
    table = shuffled(TABLE)
    found = train_at(table, params=PARAMS.model_copy(update={"max_brier_excess": 1.0}))

    ours, plain = later_brier(found, table)

    assert ours > plain - 0.003


def test_everything_needed_to_repeat_the_training_is_stored() -> None:
    model = train_at(TABLE).model

    assert model is not None
    assert model.cutoff == SESSIONS[CUTOFF]
    assert model.seed == 7
    assert model.params == PARAMS.model_dump(mode="json")
    assert model.n_train > model.n_calibration > 0
    assert {"brier", "brier_raw", "brier_climatology"} <= set(model.metrics)
    assert train_at(TABLE).model == model


@pytest.mark.parametrize(
    ("changes", "reason"),
    [
        ({"cutoff": 150}, "phiên"),
        ({"params": PARAMS.model_copy(update={"max_iterations": 1})}, "không hội tụ"),
        ({"params": PARAMS.model_copy(update={"max_brier_excess": 0.0})}, "tần suất"),
    ],
)
def test_a_failed_training_gives_the_reason_and_no_model(changes, reason: str) -> None:
    table = shuffled(TABLE) if reason == "tần suất" else TABLE

    found = train_at(table, **changes)

    assert found.model is None
    assert reason in found.detail


def test_a_missing_class_is_a_failed_training() -> None:
    only_two = replace(TABLE, codes=np.where(TABLE.codes == 2, 0, TABLE.codes))

    found = train_at(only_two)

    assert found.model is None
    assert "lớp" in found.detail


def test_a_cutoff_that_fails_keeps_the_model_of_the_cutoff_before() -> None:
    cutoffs = [SESSIONS[100], SESSIONS[600], SESSIONS[620]]
    found = train_models(
        training_data(TABLE),
        cutoffs,
        horizons={"h5": HORIZON},
        embargo=EMBARGO,
        locked=(),
        params=PARAMS,
        seed=7,
    )

    assert isinstance(found, TrainedModels)
    assert found.outcomes[cutoffs[0]]["h5"].model is None
    assert found.schedule.at(SESSIONS[599]) == {}
    # Mô hình của một mốc không phụ thuộc mốc trước có học được hay không.
    alone = train_at(TABLE, 620).model
    assert found.schedule.at(SESSIONS[650])["h5"] == alone
    assert found.schedule.at(SESSIONS[619])["h5"].cutoff == cutoffs[1]
    assert isinstance(alone.calibration, Calibration)
