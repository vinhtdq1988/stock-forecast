"""`sa state` và `sa refit`: tái học, duyệt, từ chối, khôi phục (FR-034, FR-035)."""

import json
from collections.abc import Callable, Iterator
from datetime import datetime
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner, Result

from stock_analysis.cli.app import app
from stock_analysis.core.learned import state_statuses
from tests.helpers.backtest_world import BacktestWorld
from tests.helpers.learning_world import REFITS, after, analyze, evening, learn, learning_world
from tests.helpers.ml_learning import open_ml_challenger

SetClock = Callable[[datetime], None]


def sa(world: BacktestWorld, *args: str) -> Result:
    return CliRunner().invoke(app, [*args, "--config", str(world.config_file)])


@pytest.fixture
def world(tmp_path: Path) -> Iterator[BacktestWorld]:
    found = learning_world(tmp_path / "world")
    yield found
    found.repository.close()


def candidate(world: BacktestWorld, number: int = 0) -> str:
    state_id: str = learn(world, REFITS[number]).result.state.state_id
    return state_id


def approve(world: BacktestWorld, fixed_clock: SetClock, state_id: str, number: int = 0) -> Result:
    fixed_clock(evening(REFITS[number]).replace(tzinfo=None))
    return sa(world, "state", "approve", state_id, "--note", "đã xem", "--by", "người duyệt")


def test_an_approved_state_is_used_by_the_next_forecast(
    world: BacktestWorld, fixed_clock: SetClock
) -> None:
    spec = world.context().model_spec_version
    state_id = candidate(world)

    result = approve(world, fixed_clock, state_id)

    assert result.exit_code == 0, result.output
    event = world.repository.load_state_events()[-1]
    assert (event.kind, event.actor, event.note) == ("approved", "người duyệt", "đã xem")
    assert event.at == evening(REFITS[0])
    made = analyze(world, after(REFITS[0]))
    assert {f.learned_state_version for f in made} == {state_id}
    assert {f.model_spec_version for f in made} == {spec}


def test_a_rejected_or_unknown_state_cannot_be_approved(
    world: BacktestWorld, fixed_clock: SetClock
) -> None:
    state_id = candidate(world)
    fixed_clock(evening(REFITS[0]).replace(tzinfo=None))

    assert sa(world, "state", "reject", state_id, "--note", "chưa tin").exit_code == 0
    assert state_statuses(world.repository.load_state_events()) == {state_id: "rejected"}
    for args in (("approve", state_id), ("reject", state_id), ("approve", "khong-co")):
        assert sa(world, "state", *args, "--note", "x").exit_code == 2
    assert sa(world, "state", "rollback", "--to", state_id, "--note", "x").exit_code == 2


def test_rolling_back_uses_the_older_state_and_keeps_old_forecasts(
    world: BacktestWorld, fixed_clock: SetClock
) -> None:
    first = candidate(world)
    approve(world, fixed_clock, first)
    second = candidate(world, 1)
    assert sa(world, "state", "rollback", "--to", second, "--note", "x").exit_code == 2
    approve(world, fixed_clock, second, 1)
    before = analyze(world, after(REFITS[1]))
    assert {f.learned_state_version for f in before} == {second}

    fixed_clock(evening(after(REFITS[1])).replace(tzinfo=None))
    result = sa(world, "state", "rollback", "--to", first, "--note", "bản mới kém")

    assert result.exit_code == 0, result.output
    made = analyze(world, after(REFITS[1], 2))
    assert {f.learned_state_version for f in made} == {first}
    ids = {f.forecast_id for f in before}
    stored = [f for f in world.repository.load_forecasts() if f.forecast_id in ids]
    assert sorted(stored, key=lambda f: f.forecast_id or "") == sorted(
        before, key=lambda f: f.forecast_id or ""
    )
    assert sa(world, "state", "rollback", "--to", first, "--note", "x").exit_code == 2


def test_the_list_shows_the_numbers_of_a_learned_model(world: BacktestWorld) -> None:
    """Spec 003, US2: chỉ số mô hình, khoảng ngày học và spec của bản."""
    world.clock.set(evening(REFITS[0]))
    spec = open_ml_challenger(world)
    world.context().learn(session=REFITS[0], spec=spec)
    [state] = world.repository.load_learned_states()

    text = sa(world, "state", "list").stdout

    assert spec in text
    for horizon, params in state.params.items():
        model = params.ml_trend
        assert model is not None
        [line] = [item for item in text.splitlines() if f"{horizon} ml_trend" in item]
        for piece in (
            f"{model.metrics['brier']:.4f}",
            f"{model.metrics['brier_climatology']:.4f}",
            model.trained[0].isoformat(),
            model.trained[1].isoformat(),
        ):
            assert piece in line


def test_the_list_shows_the_whole_history(world: BacktestWorld, fixed_clock: SetClock) -> None:
    first = candidate(world)
    approve(world, fixed_clock, first)
    second = candidate(world, 1)

    text = sa(world, "state", "list")
    payload: dict[str, Any] = json.loads(sa(world, "state", "list", "--json").stdout)

    assert text.exit_code == 0
    for piece in (first, second, "active", "pending", "đã xem", REFITS[0].isoformat()):
        assert piece in text.stdout
    assert [item["state_id"] for item in payload["items"]] == [first, second]
    assert [event["kind"] for event in payload["items"][0]["events"]] == ["created", "approved"]
