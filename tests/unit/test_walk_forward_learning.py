"""Backtest có tự học: tái học tuần tự theo mốc rồi gộp lại (FR-034)."""

from datetime import UTC, datetime
from typing import Any

import numpy as np
import pandas as pd
import pytest

from stock_analysis.backtest import walk_forward_learning as module
from stock_analysis.backtest.ablation import recombine, replay_signals
from stock_analysis.backtest.refit import refit
from stock_analysis.backtest.training import TrainingSchedule
from stock_analysis.backtest.walk_forward_learning import (
    LearnedRun,
    learn_walk_forward,
    learning_metrics,
)
from stock_analysis.config.schema import BootstrapConfig
from tests.helpers.learning import AGGREGATOR, SESSIONS, SETTINGS, learning, tables

HORIZONS = {"h5": 5, "h20": 20}
# Phương pháp giỏi ở h5 là `good`, ở h20 là `coin`, nên hai khung phải học ra trọng số khác nhau.
SIGNALS, LABELS = (
    pd.concat(parts, ignore_index=True)
    for parts in zip(
        tables(700, horizons={"h5": 5}),
        tables(700, horizons={"h20": 20}, accuracy={"coin": 0.5, "good": 0.0}, seed=2),
        strict=True,
    )
)
EVERY = 100
USED = SESSIONS[:700]


def forecasts() -> pd.DataFrame:
    """Bảng dự báo như engine ghi ra, với trọng số ban đầu bằng nhau."""
    rows = LABELS[["symbol", "horizon", "as_of_date"]].reset_index(drop=True)
    found = recombine(
        rows,
        replay_signals(SIGNALS),
        aggregator=AGGREGATOR,
        weights={"coin": 1.0, "good": 1.0},
        settings=SETTINGS,
    )
    return found.assign(actual=LABELS["actual"].to_numpy())


FORECASTS = forecasts()


def run(**changes: Any) -> LearnedRun:
    values: dict[str, Any] = {
        "sessions": USED,
        "anchor": SESSIONS[0],
        "embargo": 20,
        "locked": [],
        "horizons": HORIZONS,
        "initial_weights": {"coin": 1.0, "good": 1.0},
        "aggregator": AGGREGATOR,
        "settings": SETTINGS,
        "learning": learning(
            refit_every=EVERY,
            min_effective_samples=5,
            max_weight_delta=0.1,
            calibration={"min_samples": 200},
        ),
        "model_spec_version": "spec",
        "run_id": "run",
        "code_version": "code",
        "created_at": datetime(2024, 6, 1, tzinfo=UTC),
    }
    return learn_walk_forward(FORECASTS, SIGNALS, **{**values, **changes})


@pytest.fixture(scope="module")
def learned() -> LearnedRun:
    return run()


def test_every_refit_happens_on_a_scheduled_day(learned: LearnedRun) -> None:
    schedule = TrainingSchedule(USED, anchor=SESSIONS[0], refit_every=EVERY)

    assert [step.cutoff for step in learned.steps] == SESSIONS[0:700:EVERY]
    assert all(
        schedule.refit_position(step.cutoff) == schedule.position(step.cutoff)
        for step in learned.steps
    )
    assert any(step.applied for step in learned.steps)


def test_a_forecast_only_uses_a_state_learned_on_or_before_its_day(learned: LearnedRun) -> None:
    cutoffs = {step.state.state_id: step.cutoff for step in learned.steps if step.state}
    applied = {step.state.state_id for step in learned.steps if step.state and step.applied}
    frame = learned.forecasts

    used = frame[frame["state_id"].notna()]
    assert not used.empty
    assert set(used["state_id"]) == applied
    for day, state_id in zip(used["as_of_date"], used["state_id"], strict=True):
        older = [cutoff for name, cutoff in cutoffs.items() if name in applied and cutoff <= day]
        assert cutoffs[state_id] == max(older)


def test_no_forecast_is_lost_and_order_is_kept(learned: LearnedRun) -> None:
    keys = ["symbol", "horizon", "as_of_date"]

    pd.testing.assert_frame_equal(learned.forecasts[keys], FORECASTS[keys])
    sums = learned.forecasts[["p_up", "p_side", "p_down"]].sum(axis=1)
    assert np.allclose(sums, 1)


def test_each_horizon_uses_its_own_weights_and_calibration(learned: LearnedRun) -> None:
    step = next(item for item in reversed(learned.steps) if item.applied and item.state)
    assert step.state is not None
    params = step.state.params
    assert params["h5"].weights != params["h20"].weights

    last = learned.forecasts[learned.forecasts["state_id"] == step.state.state_id]
    for horizon, own in params.items():
        rows = last[last["horizon"] == horizon]
        assert own.calibration is not None
        plain = recombine(
            rows,
            replay_signals(SIGNALS),
            aggregator=AGGREGATOR,
            weights=own.weights,
            settings=SETTINGS,
        )
        expected = module.calibrate_points(
            plain[["p_up", "p_side", "p_down"]].to_numpy(dtype=float), own.calibration
        )
        assert np.allclose(rows[["p_up", "p_side", "p_down"]].to_numpy(dtype=float), expected)


def test_a_rejected_candidate_keeps_the_previous_state(monkeypatch: pytest.MonkeyPatch) -> None:
    applied: list[str] = []

    def reject_after_the_first(*args: Any, **kwargs: Any) -> Any:
        found = refit(*args, **kwargs)
        if found.outcome != "candidate" or found.state is None:
            return found
        if applied:
            return module.RefitResult("rejected", found.state, found.guards, "Không đạt: ece")
        applied.append(found.state.state_id)
        return found

    monkeypatch.setattr(module, "refit", reject_after_the_first)
    result = run()

    assert "rejected" in {step.outcome for step in result.steps}
    assert set(result.forecasts["state_id"].dropna()) == set(applied)


def test_the_metrics_compare_with_equal_weights(learned: LearnedRun) -> None:
    metrics = learning_metrics(
        learned,
        FORECASTS,
        SIGNALS,
        horizons=HORIZONS,
        aggregator=AGGREGATOR,
        settings=SETTINGS,
        bootstrap=BootstrapConfig(samples=200, block_multiple=4, confidence=0.95),
        seed=1,
    )

    h5 = metrics["horizons"]["h5"]
    known = learned.forecasts["state_id"].notna() & (FORECASTS["horizon"] == "h5")
    truth = FORECASTS[known]["actual"].map({"UP": 0, "SIDEWAYS": 1, "DOWN": 2}).to_numpy()
    columns = ["p_up", "p_side", "p_down"]
    target = np.eye(3)[truth]
    equal = ((FORECASTS[known][columns].to_numpy(dtype=float) - target) ** 2).sum(axis=1).mean()
    ours = learned.forecasts[known][columns].to_numpy(dtype=float)
    assert h5["brier_equal"] == pytest.approx(equal)
    assert h5["brier_learned"] == pytest.approx(((ours - target) ** 2).sum(axis=1).mean())
    assert h5["gain"]["value"] == pytest.approx(h5["brier_equal"] - h5["brier_learned"])
    assert h5["gain"]["ci"][0] <= h5["gain"]["value"] <= h5["gain"]["ci"][1]
    assert h5["ece_after"] < h5["ece_before"]
    assert h5["n_effective"] == pytest.approx(h5["n_days"] / 5)
    assert [step["cutoff"] for step in metrics["steps"]] == [
        day.isoformat() for day in SESSIONS[0:700:EVERY]
    ]


def test_without_any_applied_state_there_is_nothing_to_compare() -> None:
    result = run(learning=learning(refit_every=EVERY, min_effective_samples=10_000))

    metrics = learning_metrics(
        result,
        FORECASTS,
        SIGNALS,
        horizons=HORIZONS,
        aggregator=AGGREGATOR,
        settings=SETTINGS,
        bootstrap=BootstrapConfig(samples=200, block_multiple=4, confidence=0.95),
        seed=1,
    )

    assert {step.outcome for step in result.steps} == {"insufficient"}
    assert metrics["horizons"]["h5"]["n_days"] == 0
    assert metrics["horizons"]["h5"]["gain"] == {"value": None, "ci": None}
    pd.testing.assert_series_equal(
        result.forecasts["p_up"], FORECASTS["p_up"], check_exact=False, rtol=1e-9
    )
