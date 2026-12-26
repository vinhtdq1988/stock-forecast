"""Backtest và vận hành học giống nhau: cùng `T`, dữ liệu và trạng thái cha thì cùng mã (FR-034)."""

from datetime import date
from pathlib import Path
from typing import Any

import pytest

from stock_analysis.cli.composition import AppContext
from stock_analysis.pipeline.backtest import BacktestRequest, run_backtest
from stock_analysis.pipeline.experiments import register_experiment
from tests.helpers.backtest_world import BacktestWorld, calendar
from tests.helpers.learning_world import evening, learn, learning_world
from tests.helpers.ml_learning import ML_OVERLAY


def backtest_steps(world: BacktestWorld, context: AppContext) -> list[dict[str, Any]]:
    """Các mốc có trạng thái học của một lần backtest."""
    register_experiment(
        world.repository,
        config=context.config,
        calendar=calendar(),
        experiment_id="hoc",
        hypothesis="tự học tốt hơn",
        criteria="mục 11",
        now=world.clock.now(),
    )
    outcome = run_backtest(
        context.backtest_setup(),
        repository=context.repository,
        artifacts=context.artifact_store(),
        calendar=context.calendar,
        clock=context.clock,
        manual=context.manual_actions(),
        request=BacktestRequest(experiment_id="hoc"),
    )
    return [step for step in outcome.metrics["learning"]["steps"] if step["state_id"]]


def test_a_backtest_refit_and_the_daily_step_give_the_same_state(tmp_path: Path) -> None:
    world = learning_world(tmp_path / "world", refit_every=1, noninferiority_window=1)
    first = backtest_steps(world, world.context())[0]

    live = learn(world, date.fromisoformat(first["cutoff"]))

    assert live.result.state.state_id == first["state_id"]
    world.repository.close()


@pytest.mark.parametrize("times", [1, 2])
def test_a_learned_model_is_the_same_in_a_backtest_and_in_operation(
    tmp_path: Path, times: int
) -> None:
    """Spec 003, US2 tiêu chí 2; `times` lần học vẫn ra cùng một mã."""
    world = learning_world(tmp_path / "world", refit_every=1, noninferiority_window=1)
    first = backtest_steps(world, world.context().with_overlay(ML_OVERLAY))[0]
    day = date.fromisoformat(first["cutoff"])

    for _ in range(times):
        world.clock.set(evening(day))
        live = world.context().with_overlay(ML_OVERLAY).learn(session=day, force=True, dry_run=True)

    assert live.result is not None
    assert live.result.state is not None
    assert live.result.state.state_id == first["state_id"]
    assert all(item.ml_trend is not None for item in live.result.state.params.values())
    world.repository.close()
