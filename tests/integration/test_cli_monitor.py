"""`sa monitor`: xem số đo, đặt ngưỡng, thoát safe mode (FR-036, FR-037)."""

import json
from collections.abc import Callable, Iterator
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd
import pytest
from typer.testing import CliRunner, Result

from stock_analysis.cli.app import app
from stock_analysis.core.bar_merge import merge_bars
from stock_analysis.core.learned import MonitorEvent, SafeModeEvent
from tests.helpers.backtest_world import BacktestWorld
from tests.helpers.degradation_world import save_backtest
from tests.helpers.learning_world import REFITS, after, evening, learning_world
from tests.helpers.scorecard_rows import stable_forecasts

SetClock = Callable[[datetime], None]
DAY = REFITS[1]


def sa(world: BacktestWorld, *args: str) -> Result:
    return CliRunner().invoke(app, ["monitor", *args, "--config", str(world.config_file)])


@pytest.fixture
def world(tmp_path: Path, fixed_clock: SetClock) -> Iterator[BacktestWorld]:
    found = learning_world(tmp_path / "world")
    found.reload(monitoring={"drift": {"window": 20}})
    fixed_clock(evening(DAY).replace(tzinfo=None))
    yield found
    found.repository.close()


def reference(world: BacktestWorld) -> Any:
    return world.repository.latest_drift_reference(world.context().model_spec_version)


def test_calibrate_stores_limits_from_development_data(world: BacktestWorld) -> None:
    result = sa(world, "calibrate", "--json")

    assert result.exit_code == 0, result.output
    found = reference(world)
    metrics = found.payload["metrics"]
    assert {"feature:ret_1", "signal:trend:h5", "forecast:h5", "forecast:h20"} <= set(metrics)
    assert all(item["limit"] >= 0 for item in metrics.values())
    assert found.date_to.isoformat() <= "2020-02-29"  # tháng 3 trở đi còn khóa


def test_calibrate_keeps_the_old_reference_and_ignores_locked_data(world: BacktestWorld) -> None:
    sa(world, "calibrate")
    first = reference(world)
    stored = world.repository.load_bars("AAA")
    locked = stored[stored["date"] >= pd.Timestamp(2020, 3, 1)].copy()
    for column in ("open", "high", "low", "close"):
        locked[column] = locked[column] * 3
    world.repository.save_symbol_prices("AAA", merge_bars(stored, locked), None)

    sa(world, "calibrate")

    second = reference(world)
    assert second.reference_id != first.reference_id
    assert second.payload == first.payload
    row = world.repository.connection.execute("SELECT count(*) FROM drift_references").fetchone()
    assert row[0] == 2


def test_too_little_data_is_reported(world: BacktestWorld) -> None:
    world.reload(monitoring={"drift": {"window": 5000}})

    result = sa(world, "calibrate")

    assert result.exit_code == 1
    assert reference(world) is None


def test_status_shows_the_measures_and_limits(world: BacktestWorld) -> None:
    empty = sa(world, "status")
    assert empty.exit_code == 0
    assert "sa monitor calibrate" in empty.stdout

    sa(world, "calibrate")
    world.clock.set(evening(DAY))
    world.context().drift(session=DAY)
    text = sa(world, "status")
    payload = json.loads(sa(world, "status", "--json").stdout)

    assert text.exit_code == 0
    assert "feature:ret_1" in text.stdout
    [item] = payload["items"]
    assert item["session"] == DAY.isoformat()
    assert item["safe_mode"] is None
    measured = {row["name"]: row for row in item["measures"]}
    assert measured["feature:ret_1"]["value"] is not None
    assert measured["feature:ret_1"]["limit"] is not None


def backtest_of_the_champion(world: BacktestWorld) -> str:
    context = world.context()
    return save_backtest(
        world.repository,
        context.artifact_store(),
        stable_forecasts(300, seed=3),
        spec=context.model_spec_version,
    )


def test_calibrate_also_stores_the_degradation_limit_with_its_reference_period(
    world: BacktestWorld,
) -> None:
    run_id = backtest_of_the_champion(world)

    result = sa(world, "calibrate")

    assert result.exit_code == 0, result.output
    found = reference(world).payload["sequential"]
    assert found["backtest_run_id"] == run_id
    item = found["horizons"]["h5"]
    assert item["reference"]["limit"] > 0
    assert item["date_from"] in result.stdout
    assert item["date_to"] in result.stdout


def test_calibrate_without_a_backtest_says_what_is_missing(world: BacktestWorld) -> None:
    result = sa(world, "calibrate")

    assert result.exit_code == 0, result.output  # ngưỡng drift vẫn được đặt
    assert "sa backtest" in result.stdout
    assert reference(world).payload.get("sequential") is None


def test_status_shows_the_degradation_series(world: BacktestWorld) -> None:
    backtest_of_the_champion(world)
    sa(world, "calibrate")
    spec = world.context().model_spec_version
    world.repository.save_monitor_events(
        [
            MonitorEvent(
                kind="sequential",
                key=f"{spec}:h5",
                session=DAY,
                payload={
                    "value": 1.5,
                    "peak": 2.5,
                    "limit": 8.0,
                    "sessions": 12,
                    "baseline": "random",
                    "crossed": None,
                    "last_day": DAY.isoformat(),
                },
                at=evening(DAY),
            )
        ]
    )

    text = sa(world, "status").stdout
    [item] = json.loads(sa(world, "status", "--json").stdout)["items"]

    assert "Suy giảm" in text
    assert "1.5000" in text
    [row] = item["sequential"]
    assert (row["horizon"], row["value"], row["limit"]) == ("h5", 1.5, 8.0)


def test_resume_needs_a_reason_and_an_active_safe_mode(world: BacktestWorld) -> None:
    assert sa(world, "resume", "--reason", "x").exit_code == 2  # không ở safe mode
    world.repository.save_safe_mode_event(
        SafeModeEvent(
            kind="enter",
            actor="system",
            reason="nguồn sửa giá",
            effective_from=after(DAY),
            keys=("k",),
            at=evening(REFITS[0]),
        )
    )

    assert "nguồn sửa giá" in sa(world, "status").stdout
    assert sa(world, "resume").exit_code == 2
    assert sa(world, "resume", "--reason", "  ").exit_code == 2
    done = sa(world, "resume", "--reason", "đã đối chiếu", "--by", "vinh")

    assert done.exit_code == 0, done.output
    event = world.repository.load_safe_mode_events()[-1]
    assert (event.kind, event.actor, event.reason) == ("exit", "vinh", "đã đối chiếu")
