"""Backtest và vận hành học giống nhau: cùng `T`, dữ liệu và trạng thái cha thì cùng mã (FR-034)."""

from datetime import date
from pathlib import Path

from stock_analysis.pipeline.backtest import BacktestRequest, run_backtest
from stock_analysis.pipeline.experiments import register_experiment
from tests.helpers.backtest_world import calendar
from tests.helpers.learning_world import learn, learning_world


def test_a_backtest_refit_and_the_daily_step_give_the_same_state(tmp_path: Path) -> None:
    world = learning_world(tmp_path / "world", refit_every=1, noninferiority_window=1)
    register_experiment(
        world.repository,
        config=world.config,
        calendar=calendar(),
        experiment_id="hoc",
        hypothesis="tự học tốt hơn",
        criteria="mục 11",
        now=world.clock.now(),
    )
    context = world.context()
    outcome = run_backtest(
        context.backtest_setup(),
        repository=context.repository,
        artifacts=context.artifact_store(),
        calendar=context.calendar,
        clock=context.clock,
        manual=context.manual_actions(),
        request=BacktestRequest(experiment_id="hoc"),
    )
    steps = [step for step in outcome.metrics["learning"]["steps"] if step["state_id"]]
    first = steps[0]

    live = learn(world, date.fromisoformat(first["cutoff"]))

    assert live.result.state.state_id == first["state_id"]
    world.repository.close()
