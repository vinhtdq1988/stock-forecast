"""`sa refit`: tái học ngay (FR-034)."""

import json
from collections.abc import Callable, Iterator
from datetime import datetime
from pathlib import Path

import pytest
from typer.testing import CliRunner, Result

from stock_analysis.cli.app import app
from tests.helpers.backtest_world import BacktestWorld
from tests.helpers.learning_world import REFITS, evening, learning_world


@pytest.fixture
def world(tmp_path: Path, fixed_clock: Callable[[datetime], None]) -> Iterator[BacktestWorld]:
    fixed_clock(evening(REFITS[0]).replace(tzinfo=None))
    found = learning_world(tmp_path / "world")
    yield found
    found.repository.close()


def refit(world: BacktestWorld, *args: str) -> Result:
    return CliRunner().invoke(app, ["refit", *args, "--config", str(world.config_file)])


def test_a_dry_run_prints_every_guard_and_writes_nothing(world: BacktestWorld) -> None:
    result = refit(world, "--dry-run")

    assert result.exit_code == 0, result.output
    for name in ("effective_samples", "finite", "weight_bounds", "max_change", "noninferiority"):
        assert name in result.stdout
    assert world.repository.load_learned_states() == []
    assert world.repository.load_state_events() == []
    assert world.repository.list_alerts() == []


def test_a_refit_leaves_a_state_waiting_and_the_json_is_valid(world: BacktestWorld) -> None:
    result = refit(world, "--json")

    payload = json.loads(result.stdout)
    [state] = world.repository.load_learned_states()
    assert payload["status"] == "ok"
    assert payload["items"][0]["outcome"] == "candidate"
    assert payload["items"][0]["state_id"] == state.state_id
    assert payload["items"][0]["guards"]


def test_learning_switched_off_is_said_clearly(world: BacktestWorld) -> None:
    world.reload(learning={"enabled": False})

    result = refit(world)

    assert result.exit_code == 2
    assert "learning.enabled" in result.output
