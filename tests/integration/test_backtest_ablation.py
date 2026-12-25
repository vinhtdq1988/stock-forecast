"""`sa backtest --ablation` trên dữ liệu giả (US5, lát B)."""

import json
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner, Result

from stock_analysis.cli.app import app
from tests.helpers.backtest_world import NOW, BacktestWorld, create_backtest_world

NEW = ["experiment", "new", "--id", "phase1", "--hypothesis", "h5 tốt", "--criteria", "mục 11"]
ABLATE = ["backtest", "--experiment", "phase1", "--ablation"]


def sa(world: BacktestWorld, *args: str) -> Result:
    return CliRunner().invoke(app, [*args, "--config", str(world.config_file)])


def sa_json(world: BacktestWorld, *args: str) -> tuple[int, dict[str, Any]]:
    result = sa(world, *args, "--json")
    return result.exit_code, json.loads(result.stdout)


@pytest.fixture
def world(tmp_path: Path, fixed_clock: Callable[[datetime], None]) -> BacktestWorld:
    fixed_clock(NOW)
    found = create_backtest_world(tmp_path / "world")
    found.repository.close()
    assert sa(found, *NEW).exit_code == 0
    return found


def saved_ablation(item: dict[str, Any]) -> dict[str, Any]:
    directory = Path(item["report_path"]).parent
    metrics: dict[str, Any] = json.loads((directory / "metrics.json").read_text(encoding="utf-8"))
    found: dict[str, Any] = metrics["ablation"]
    return found


def test_an_ablation_run_prints_the_summary_and_writes_ablation_md(world: BacktestWorld) -> None:
    result = sa(world, *ABLATE)

    assert result.exit_code == 0, result.stdout
    assert "Ablation:" in result.stdout
    assert "chỉ là đề xuất" in result.stdout
    assert "Báo cáo ablation:" in result.stdout
    code, payload = sa_json(world, *ABLATE)
    assert code == 0, payload
    [item] = payload["items"]
    assert Path(item["ablation_path"]).is_file()
    assert Path(item["ablation_path"]).name == "ablation.md"
    assert (Path(item["ablation_path"]).parent / "signals.parquet").is_file()


def test_two_runs_on_the_same_data_give_the_same_ablation(world: BacktestWorld) -> None:
    _, first = sa_json(world, *ABLATE)
    _, second = sa_json(world, *ABLATE)

    assert first["items"][0]["run_id"] != second["items"][0]["run_id"]
    assert saved_ablation(first["items"][0]) == saved_ablation(second["items"][0])


def ablate_candidate(world: BacktestWorld, analyzers: str) -> tuple[int, dict[str, Any]]:
    """Đăng ký đúng cấu trúc ứng viên rồi đo: cấu trúc khác bản đăng ký thì bị từ chối."""
    new = [part if part != "phase1" else "candidate" for part in NEW]
    assert sa(world, *new, "--analyzers", analyzers).exit_code == 0
    return sa_json(
        world, "backtest", "--experiment", "candidate", "--ablation", "--analyzers", analyzers
    )


def test_a_structure_other_than_the_registered_one_exits_with_code_2(
    world: BacktestWorld,
) -> None:
    code, payload = sa_json(world, *ABLATE, "--analyzers", "trend,momentum")

    assert code == 2, payload
    assert world.repository.list_backtest_runs() == []


def test_analyzers_choose_which_methods_are_measured(world: BacktestWorld) -> None:
    code, payload = ablate_candidate(world, "trend,momentum")

    assert code == 0, payload
    horizon = saved_ablation(payload["items"][0])["horizons"]["h5"]
    assert sorted(horizon["drop"]) == ["momentum", "trend"]
    assert sorted(horizon["solo"]) == ["momentum", "trend"]


def test_an_unknown_analyzer_exits_with_code_2_and_saves_nothing(world: BacktestWorld) -> None:
    code, payload = sa_json(world, *ABLATE, "--analyzers", "trend,khong-co")

    assert code == 2
    assert "khong-co" in payload["errors"][0]["message"]
    assert world.repository.list_backtest_runs() == []


@pytest.mark.parametrize(
    "arguments",
    [
        ["backtest", "--ablation"],  # thí nghiệm exploration
        [*ABLATE, "--open-holdout", "--yes"],
        ["backtest", "--experiment", "phase1", "--analyzers", "trend"],  # thiếu --ablation
    ],
)
def test_a_refused_request_exits_with_code_2(world: BacktestWorld, arguments: list[str]) -> None:
    code, payload = sa_json(world, *arguments)

    assert code == 2, payload
    assert world.repository.list_backtest_runs() == []
    assert world.repository.list_holdout_usage() == []


def saved_metrics(item: dict[str, Any]) -> dict[str, Any]:
    directory = Path(item["report_path"]).parent
    found: dict[str, Any] = json.loads((directory / "metrics.json").read_text(encoding="utf-8"))
    return found


def test_pattern_statistics_are_recorded_only_with_patterns(world: BacktestWorld) -> None:
    _, without = sa_json(world, *ABLATE)
    code, payload = ablate_candidate(world, "trend,patterns")

    assert code == 0, payload
    assert "pattern_stats" not in saved_metrics(without["items"][0])
    found = saved_metrics(payload["items"][0])
    patterns = found["pattern_stats"]
    assert patterns["h5"]
    tested = sum(e["p"] is not None for h in patterns.values() for e in h.values())
    horizons = found["ablation"]["horizons"].values()
    methods = sum(len(h["drop"]) + len(h["solo"]) for h in horizons)
    assert found["ablation"]["m"] == methods + tested
