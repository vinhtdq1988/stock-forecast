"""`sa promote` (spec 003, US1)."""

import getpass
import json
from collections.abc import Callable, Iterator
from datetime import datetime
from pathlib import Path

import pytest
from typer.testing import CliRunner, Result

from stock_analysis.cli.app import app
from tests.helpers.backtest_world import NOW, BacktestWorld, create_backtest_world
from tests.helpers.promotion_world import OVERLAY, fill_ready

NAMES = ("backtest", "shadow", "alerts", "approver")


@pytest.fixture
def world(tmp_path: Path, fixed_clock: Callable[[datetime], None]) -> Iterator[BacktestWorld]:
    fixed_clock(NOW)
    found = create_backtest_world(tmp_path / "world")
    context = found.context()
    fill_ready(
        found.repository,
        champion=context.model_spec_version,
        spec=context.with_overlay(OVERLAY).model_spec_version,
    )
    yield found
    found.repository.close()


def promote(world: BacktestWorld, *args: str) -> Result:
    [saved] = world.repository.load_challengers()
    options = ["--spec", saved.model_spec_version, *args, "--config", str(world.config_file)]
    return CliRunner().invoke(app, ["promote", *options])


def test_a_dry_run_prints_every_condition_and_writes_nothing(world: BacktestWorld) -> None:
    events = world.repository.load_challenger_events()

    result = promote(world, "--dry-run", "--confirm", "--note", "thử")

    assert result.exit_code == 0, result.output
    for name in NAMES:
        assert name in result.output
    assert world.repository.load_promotions() == []
    assert world.repository.load_challenger_events() == events


@pytest.mark.parametrize("args", [(), ("--confirm",), ("--note", "tốt hơn")])
def test_without_a_confirmation_and_a_note_nothing_is_promoted(
    world: BacktestWorld, args: tuple[str, ...]
) -> None:
    result = promote(world, *args)

    assert result.exit_code == 3
    for name in NAMES:
        assert name in result.output
    assert world.repository.load_promotions() == []


@pytest.mark.parametrize("by", ["vinh", None])
def test_the_approver_is_the_option_or_the_user_of_this_computer(
    world: BacktestWorld, by: str | None
) -> None:
    chosen = () if by is None else ("--by", by)

    result = promote(world, "--confirm", "--note", "tốt hơn", *chosen, "--json")

    assert result.exit_code == 0, result.output
    [saved] = world.repository.load_promotions()
    assert (saved.approver, saved.note) == (by or getpass.getuser(), "tốt hơn")
    [item] = json.loads(result.stdout)["items"]
    assert item["passed"] is True
    assert [c["name"] for c in item["conditions"]] == list(NAMES)
    assert item["effective_from"] == saved.effective_from.isoformat()


def test_a_running_pipeline_blocks_the_promotion(world: BacktestWorld) -> None:
    with world.context().run_lock().hold():
        result = promote(world, "--confirm", "--note", "tốt hơn")

    assert result.exit_code == 3
    assert "đang bị khóa" in result.output
    assert world.repository.load_promotions() == []


def test_an_unknown_model_is_a_usage_error(world: BacktestWorld) -> None:
    args = ["promote", "--spec", "khong-co", "--config", str(world.config_file)]

    result = CliRunner().invoke(app, args)

    assert result.exit_code == 2
    assert "khong-co" in result.output
