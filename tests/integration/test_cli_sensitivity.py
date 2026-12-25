"""`sa sensitivity` trên dữ liệu giả (US5, lát F)."""

import json
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Any

import pytest
import yaml
from typer.testing import CliRunner, Result

from stock_analysis.cli.app import app
from tests.helpers.backtest_world import NOW, BacktestWorld, create_backtest_world

NEW = ["experiment", "new", "--id", "phase1", "--hypothesis", "h5 tốt", "--criteria", "mục 11"]
UNLOCKED = {"2020-01", "2020-02"}


def sa(world: BacktestWorld, *args: str) -> Result:
    return CliRunner().invoke(app, [*args, "--config", str(world.config_file)])


@pytest.fixture
def world(tmp_path: Path, fixed_clock: Callable[[datetime], None]) -> BacktestWorld:
    fixed_clock(NOW)
    found = create_backtest_world(tmp_path / "world")
    # Vùng dữ liệu của thế giới giả chỉ có hai cửa sổ không khóa.
    found.reload(sensitivity={"oos_windows": 1})
    found.repository.close()
    assert sa(found, *NEW).exit_code == 0
    return found


def grid_file(world: BacktestWorld, params: dict[str, Any]) -> str:
    path = world.directory / "grid.yaml"
    path.write_text(yaml.safe_dump({"analyzer": "trend", "params": params}), encoding="utf-8")
    return str(path)


def run(world: BacktestWorld, experiment: str, params: dict[str, Any]) -> tuple[int, Any]:
    result = sa(
        world,
        "sensitivity",
        "--experiment",
        experiment,
        "--grid",
        grid_file(world, params),
        "--json",
    )
    return result.exit_code, json.loads(result.stdout)


def test_a_grid_run_counts_the_points_and_never_touches_the_holdout(world: BacktestWorld) -> None:
    code, payload = run(world, "phase1", {"fast": [10, 20], "slow": [40, 50]})

    assert code == 0, payload
    [item] = payload["items"]
    # Điểm (20, 50) trùng cấu hình hiện tại nên bốn điểm chỉ thêm ba biến thể.
    assert item["n_variants"] == 4
    assert set(item["windows"]) == UNLOCKED
    assert world.repository.list_holdout_usage() == []
    report = Path(item["sensitivity_path"])
    assert report.name == "sensitivity.md"
    assert report.is_file()
    metrics = json.loads((report.parent / "metrics.json").read_text(encoding="utf-8"))
    assert len(metrics["sensitivity"]["horizons"]["h5"]["points"]) == 4
    assert len(metrics["variant_specs"]) == 4

    _, again = run(world, "phase1", {"fast": [10, 20], "slow": [40, 50]})
    assert again["items"][0]["n_variants"] == 4


@pytest.mark.parametrize(
    ("experiment", "params"),
    [("exploration", {"fast": [10]}), ("phase1", {"k": [0.5]}), ("phase1", {"nope": [1]})],
)
def test_a_refused_grid_exits_with_code_2_and_saves_nothing(
    world: BacktestWorld, experiment: str, params: dict[str, Any]
) -> None:
    code, payload = run(world, experiment, params)

    assert code == 2, payload
    assert world.repository.list_backtest_runs() == []
    assert world.repository.list_holdout_usage() == []
