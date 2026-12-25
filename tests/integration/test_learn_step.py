"""Bước `learn`: tái học đúng lịch, tạo ứng viên chờ duyệt (FR-034, FR-035)."""

from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from stock_analysis.core.errors import ConfigError
from stock_analysis.core.learned import state_statuses
from stock_analysis.pipeline import learn as module
from tests.helpers.backtest_world import BacktestWorld
from tests.helpers.learning_world import REFITS, after, analyze, learn, learning_world


@pytest.fixture
def world(tmp_path: Path) -> Iterator[BacktestWorld]:
    found = learning_world(tmp_path / "world")
    yield found
    found.repository.close()


def statuses(world: BacktestWorld) -> list[str]:
    return list(state_statuses(world.repository.load_state_events()).values())


def reject(monkeypatch: pytest.MonkeyPatch) -> None:
    """Giả như mọi ứng viên không đạt rào chắn."""
    real = module.refit

    def refused(*args: Any, **kwargs: Any) -> Any:
        found = real(*args, **kwargs)
        if found.outcome != "candidate":
            return found
        return replace(found, outcome="rejected", detail="Không đạt: noninferiority (h5)")

    monkeypatch.setattr(module, "refit", refused)


def test_a_candidate_waits_and_the_next_forecast_keeps_the_old_state(world: BacktestWorld) -> None:
    result = learn(world, REFITS[0])

    assert (result.outcome, result.cutoff) == ("candidate", REFITS[0])
    assert statuses(world) == ["pending"]
    assert "sa state approve" in result.message
    assert {f.learned_state_version for f in analyze(world, after(REFITS[0]))} == {None}


def test_nothing_happens_between_two_refit_days(world: BacktestWorld) -> None:
    learn(world, REFITS[0])

    again = learn(world, after(REFITS[0]))

    assert again.outcome == "not_due"
    assert REFITS[0].isoformat() in again.message
    assert len(world.repository.load_learned_states()) == 1


def test_a_missed_refit_day_is_caught_up_with_the_same_cutoff(world: BacktestWorld) -> None:
    result = learn(world, after(REFITS[0], 2))

    assert (result.outcome, result.cutoff) == ("candidate", REFITS[0])


def test_a_rejected_candidate_keeps_the_old_state_and_raises_one_alert(
    world: BacktestWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    reject(monkeypatch)

    learn(world, REFITS[0])
    result = learn(world, REFITS[1])

    assert result.outcome == "rejected"
    assert set(statuses(world)) == {"rejected"}
    [alert] = world.repository.list_alerts()
    assert (alert.kind, alert.occurrences) == ("refit_rejected", 2)
    assert "noninferiority" in alert.message


def test_a_newer_candidate_replaces_the_waiting_one(world: BacktestWorld) -> None:
    learn(world, REFITS[0])
    learn(world, REFITS[1])

    assert statuses(world) == ["superseded", "pending"]


def test_auto_apply_uses_the_candidate_and_records_it(tmp_path: Path) -> None:
    world = learning_world(tmp_path / "auto", auto_apply=True)

    result = learn(world, REFITS[0])

    events = world.repository.load_state_events()
    assert [(event.kind, event.actor) for event in events] == [
        ("created", "system"),
        ("approved", "system"),
    ]
    used = {f.learned_state_version for f in analyze(world, after(REFITS[0]))}
    assert used == {result.result.state.state_id}
    world.repository.close()


def test_without_new_labels_there_is_no_new_state(world: BacktestWorld) -> None:
    # Từ giữa tháng 4, mọi nhãn dùng được đều đã biết: phần còn lại nằm trong cửa sổ khóa.
    learn(world, REFITS[-2])
    result = learn(world, REFITS[-1])

    assert result.outcome == "no_new_labels"
    assert "nhãn mới" in result.message
    assert statuses(world) == ["pending"]


def test_a_dry_run_writes_nothing(world: BacktestWorld) -> None:
    result = learn(world, REFITS[0], dry_run=True)

    assert result.outcome == "candidate"
    assert world.repository.load_learned_states() == []
    assert world.repository.load_state_events() == []
    assert world.repository.load_monitor_events() == []
    assert world.repository.list_alerts() == []


def test_learning_that_is_switched_off_is_refused(world: BacktestWorld) -> None:
    world.reload(learning={"enabled": False})

    with pytest.raises(ConfigError, match=r"learning\.enabled"):
        learn(world, REFITS[0])
    assert "learn" not in [step.name for step in world.context().post_steps()]


def test_the_step_runs_after_monitor_and_before_report(world: BacktestWorld) -> None:
    assert [step.name for step in world.context().post_steps()] == ["monitor", "learn", "report"]
