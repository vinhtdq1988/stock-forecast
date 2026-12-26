"""Tái học hằng ngày cho champion và challenger có học máy (spec 003, US2, tiêu chí 4 và 5)."""

from collections.abc import Iterator
from dataclasses import replace
from datetime import date
from pathlib import Path
from typing import Any

import pytest

from stock_analysis.backtest import ml_training
from stock_analysis.backtest.softmax_fit import fit_softmax
from stock_analysis.core.learned import state_statuses
from stock_analysis.core.models import Forecast
from stock_analysis.pipeline import learn as module
from stock_analysis.pipeline.analyze import run_analyze
from stock_analysis.pipeline.learned_state import approve_state, rollback_state
from stock_analysis.pipeline.steps import StepContext
from tests.helpers.backtest_world import BacktestWorld
from tests.helpers.learning_world import REFITS, after, evening, learning_world
from tests.helpers.ml_learning import EXPERIMENT, ML_OVERLAY, ml_overlay, open_ml_challenger


@pytest.fixture
def world(tmp_path: Path) -> Iterator[BacktestWorld]:
    found = learning_world(tmp_path / "world")
    yield found
    found.repository.close()


def run_step(world: BacktestWorld, number: int = 0) -> str:
    """Chạy bước `learn` của pipeline vào tối của mốc học thứ `number`."""
    return run_step_on(world, REFITS[number])


def run_step_on(world: BacktestWorld, day: date) -> str:
    world.clock.set(evening(day))
    [step] = [item for item in world.context().post_steps() if item.name == "learn"]
    context = StepContext(
        session=day, run_id=f"run-{day}", trigger="manual", notify=True, symbols=()
    )
    return step.run(context).message


def analyze(world: BacktestWorld, overlay: dict[str, Any], number: int) -> list[Forecast]:
    """Dự báo của challenger ở phiên ngay sau mốc học thứ `number`."""
    day = after(REFITS[number])
    world.clock.set(evening(day))
    context = world.context().with_overlay(overlay)
    result = run_analyze(
        context.analysis_setup(),
        repository=context.repository,
        calendar=context.calendar,
        clock=context.clock,
        manual=context.manual_actions(),
        as_of=day,
        role="challenger",
        experiment_id=EXPERIMENT,
        step="challenger:thu",
    )
    return [forecast for item in result.symbols for forecast in item.forecasts]


def states(world: BacktestWorld, spec: str) -> dict[str, str]:
    events = world.repository.load_state_events()
    found = state_statuses(events)
    return {
        item.state_id: found[item.state_id]
        for item in world.repository.load_learned_states(model_spec_version=spec)
    }


def methods(forecasts: list[Forecast]) -> set[str]:
    return {part.analyzer_id for item in forecasts for part in item.contributions}


def open_alerts(world: BacktestWorld) -> set[tuple[str, str]]:
    return {(item.kind, item.subject) for item in world.repository.list_alerts()}


def test_a_new_model_waits_for_approval_before_it_is_used(world: BacktestWorld) -> None:
    champion = world.context().model_spec_version
    spec = open_ml_challenger(world)

    message = run_step(world)

    assert spec in message
    assert list(states(world, champion).values()) == ["pending"]
    [state_id] = states(world, spec)
    [state] = world.repository.load_learned_states(model_spec_version=spec)
    assert states(world, spec) == {state_id: "pending"}
    assert all(item.ml_trend is not None for item in state.params.values())
    before = analyze(world, ML_OVERLAY, 0)
    assert "ml_trend" not in methods(before)

    approve_state(world.repository, state_id, actor="vinh", note="đã xem", now=evening(REFITS[1]))
    used = analyze(world, ML_OVERLAY, 1)

    assert "ml_trend" in methods(used)
    assert {item.learned_state_version for item in used} == {state_id}


def test_the_previous_model_can_be_restored(world: BacktestWorld) -> None:
    spec = open_ml_challenger(world)
    run_step(world, 0)
    [first] = states(world, spec)
    approve_state(world.repository, first, actor="vinh", note="x", now=evening(REFITS[0]))
    run_step(world, 1)
    [second] = set(states(world, spec)) - {first}
    approve_state(world.repository, second, actor="vinh", note="x", now=evening(REFITS[1]))

    rollback_state(world.repository, first, actor="vinh", note="kém", now=evening(REFITS[1]))

    assert {item.learned_state_version for item in analyze(world, ML_OVERLAY, 1)} == {first}


def test_too_few_samples_keep_the_old_model_and_raise_an_alert(world: BacktestWorld) -> None:
    overlay = ml_overlay(min_train_sessions=5000)
    spec = open_ml_challenger(world, overlay)

    run_step(world)

    assert ("training_failed", spec) in open_alerts(world)
    for state in world.repository.load_learned_states(model_spec_version=spec):
        assert all(item.ml_trend is None for item in state.params.values())


def test_a_failed_training_keeps_the_model_of_the_approved_state(
    world: BacktestWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    spec = open_ml_challenger(world)
    run_step(world, 0)
    [first] = states(world, spec)
    approve_state(world.repository, first, actor="vinh", note="x", now=evening(REFITS[0]))
    real = fit_softmax
    with monkeypatch.context() as patch:
        patch.setattr(
            ml_training,
            "fit_softmax",
            lambda *a, **k: replace(real(*a, **k), converged=False, detail="Không hội tụ"),
        )
        run_step(world, 1)

    old, new = world.repository.load_learned_states(model_spec_version=spec)
    assert {name: item.ml_trend for name, item in new.params.items()} == {
        name: item.ml_trend for name, item in old.params.items()
    }
    [alert] = [item for item in world.repository.list_alerts() if item.kind == "training_failed"]
    assert "Không hội tụ" in alert.message

    run_step(world, 2)

    assert ("training_failed", spec) not in open_alerts(world)


def test_a_broken_challenger_does_not_stop_the_champion_or_the_others(
    world: BacktestWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    champion = world.context().model_spec_version
    broken = open_ml_challenger(world)
    other = open_ml_challenger(world, ml_overlay(l2=2.0), name="hoc-may-2")
    real = module.development_data

    def fail(setup: Any, **kwargs: Any) -> Any:
        if setup.version.model_spec_version == broken:
            raise RuntimeError("hỏng")
        return real(setup, **kwargs)

    monkeypatch.setattr(module, "development_data", fail)

    message = run_step(world)

    assert "hỏng" in message
    assert ("training_failed", broken) in open_alerts(world)
    assert states(world, broken) == {}
    assert len(states(world, champion)) == len(states(world, other)) == 1


def test_a_candidate_closes_only_its_own_rejection_and_the_champion_the_old_one(
    world: BacktestWorld,
) -> None:
    spec = open_ml_challenger(world)
    champion = world.context().model_spec_version
    now = evening(REFITS[0])
    for subject in ("refit", "specKHAC", spec, champion):
        world.repository.raise_alert("refit_rejected", subject, "bị từ chối", at=now)

    run_step(world)

    assert open_alerts(world) == {("refit_rejected", "specKHAC")}


def test_a_challenger_does_not_close_the_old_alert_of_the_champion(world: BacktestWorld) -> None:
    open_ml_challenger(world)
    world.reload(learning={"enabled": False})
    world.repository.raise_alert("refit_rejected", "refit", "bị từ chối", at=evening(REFITS[0]))

    message = run_step(world)

    assert "đang tắt" in message
    assert ("refit_rejected", "refit") in open_alerts(world)


def test_each_model_has_its_own_signal_cache(
    world: BacktestWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    open_ml_challenger(world)
    # Tháng 3 và 4 còn khóa, nên dùng hai mốc ở tháng 1 và 2 để mốc sau có thêm ngày mới.
    run_step_on(world, date(2020, 1, 31))
    starts = []
    real = module.run_signals

    def spy(*args: Any, **kwargs: Any) -> Any:
        starts.append(min(window.start for window in kwargs["settings"].windows))
        return real(*args, **kwargs)

    monkeypatch.setattr(module, "run_signals", spy)

    run_step_on(world, date(2020, 2, 28))

    # Cả hai mô hình chỉ tính phần sau mốc trước, không tính lại từ đầu tháng 1.
    assert len(starts) == 2
    assert all(day > date(2020, 1, 20) for day in starts)


def test_a_price_change_in_another_symbol_refreshes_the_cached_signals(
    world: BacktestWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Mô hình học chung mọi mã, nên giá của BBB đổi thì tín hiệu `ml_trend` của AAA cũng đổi."""
    spec = open_ml_challenger(world)
    context = world.context().with_overlay(ML_OVERLAY)
    run_step(world, 0)
    bars = world.repository.load_bars("BBB")
    bars.loc[50, "close"] = bars.loc[50, "close"] * 1.001
    real_load = type(world.repository).load_bars
    monkeypatch.setattr(
        type(world.repository),
        "load_bars",
        lambda self, symbol: bars if symbol == "BBB" else real_load(self, symbol),
    )
    symbols: list[str] = []
    real = module.run_signals

    def spy(factory: Any, items: Any, **kwargs: Any) -> Any:
        symbols.extend(item.instrument.symbol for item in items)
        return real(factory, items, **kwargs)

    monkeypatch.setattr(module, "run_signals", spy)

    context.learn(session=REFITS[0], force=True, dry_run=True)

    assert spec == context.model_spec_version
    assert sorted(symbols) == ["AAA", "BBB"]
