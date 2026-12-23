"""`sa scorecard`: xem bảng điểm của dự báo thật đã lưu (FR-019)."""

import json
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner, Result

from stock_analysis.adapters.storage.artifacts import FileArtifactStore
from stock_analysis.adapters.storage.sqlite.repository import SqliteRepository
from stock_analysis.cli.app import app
from stock_analysis.config.loader import load_config
from stock_analysis.pipeline.scorecard import run_scorecard
from stock_analysis.reporting.disclaimer import ENGLISH, VIETNAMESE
from tests.helpers.backtest_frames import forecasts
from tests.helpers.clock import FakeClock
from tests.helpers.pipeline_world import ROOT
from tests.helpers.scorecard_rows import scored_rows, stable_forecasts, store_scored

SPEC_A, SPEC_B = "specAAAAAAAA", "specBBBBBBBB"


def sa(config: Path, *args: str) -> Result:
    return CliRunner().invoke(app, [*args, "--config", str(config)])


def sa_json(config: Path, *args: str) -> tuple[int, dict[str, Any]]:
    result = sa(config, *args, "--json")
    return result.exit_code, json.loads(result.stdout)


@pytest.fixture
def scored(
    temp_config: Path, workdir: Path, fixed_clock: Callable[[datetime], None], clock: FakeClock
) -> Path:
    """Cơ sở dữ liệu của lệnh đã có snapshot của hai model spec."""
    database = workdir / "db" / "stock_analysis.sqlite"
    database.parent.mkdir(parents=True)
    repository = SqliteRepository(database)
    try:
        repository.migrate()
        store_scored(
            repository,
            {
                SPEC_A: scored_rows(forecasts(), spec=SPEC_A),
                SPEC_B: scored_rows(stable_forecasts(70, seed=1), spec=SPEC_B),
            },
        )
        run_scorecard(
            repository=repository,
            artifacts=FileArtifactStore(workdir / "artifacts"),
            config=load_config(base_dir=ROOT, env={}),
            clock=clock,
            code_version="abc123",
        )
    finally:
        repository.close()
    return temp_config


def test_the_default_view_has_one_item_per_model_spec_with_its_headline_cells(
    scored: Path,
) -> None:
    code, payload = sa_json(scored, "scorecard")

    assert (code, payload["status"], payload["errors"]) == (0, "ok", [])
    assert [item["model_spec_version"] for item in payload["items"]] == [SPEC_A, SPEC_B]
    for item in payload["items"]:
        assert item["cells"]
        assert {cell["kind"] for cell in item["cells"]} == {"all"}
    assert payload["run_id"]
    assert payload["disclaimer"] == {"vi": VIETNAMESE, "en": ENGLISH}


def test_the_window_and_horizon_filter_the_cells(scored: Path) -> None:
    _, payload = sa_json(scored, "scorecard", "--window", "all", "--horizon", "h5")

    for item in payload["items"]:
        assert {(cell["window"], cell["horizon"]) for cell in item["cells"]} == {("all", "h5")}


def test_by_symbol_and_by_analyzer_show_those_rows(scored: Path) -> None:
    _, symbols = sa_json(scored, "scorecard", "--by", "symbol", "--window", "all")
    _, methods = sa_json(scored, "scorecard", "--by", "analyzer", "--window", "all")

    first = symbols["items"][0]["cells"]
    assert {cell["scope"] for cell in first if cell["horizon"] == "h5"} == {"AAA", "BBB"}
    # Dữ liệu thử không lưu kết quả từng phương pháp, nên chưa có hàng theo phương pháp.
    assert methods["status"] == "ok"
    assert methods["items"][0]["cells"] == []


def test_by_spec_is_the_default_grouping(scored: Path) -> None:
    _, explicit = sa_json(scored, "scorecard", "--by", "spec")
    _, default = sa_json(scored, "scorecard")

    assert explicit["items"] == default["items"]


def test_the_screen_has_the_table_and_the_disclaimer(scored: Path) -> None:
    result = sa(scored, "scorecard")

    assert result.exit_code == 0
    assert SPEC_A in result.stdout
    assert SPEC_B in result.stdout
    assert "| Khung" in result.stdout
    assert VIETNAMESE in result.stdout
    assert ENGLISH in result.stdout


def test_without_a_snapshot_it_says_no_forecast_has_matured(
    temp_config: Path, fixed_clock: Callable[[datetime], None]
) -> None:
    code, payload = sa_json(temp_config, "scorecard")

    assert (code, payload["status"], payload["items"]) == (0, "ok", [])
    result = sa(temp_config, "scorecard")
    assert "chưa có dự báo đáo hạn" in result.stdout


@pytest.mark.parametrize(
    "arguments",
    [["--by", "month"], ["--window", "7"], ["--window", "abc"], ["--horizon", "h999"]],
)
def test_a_wrong_option_is_a_usage_error(scored: Path, arguments: list[str]) -> None:
    code, payload = sa_json(scored, "scorecard", *arguments)

    assert code == 2
    assert payload["status"] == "failed"
    assert payload["errors"]


def test_an_invalid_configuration_exits_with_2(tmp_path: Path) -> None:
    assert sa(tmp_path / "missing.yaml", "scorecard").exit_code == 2
