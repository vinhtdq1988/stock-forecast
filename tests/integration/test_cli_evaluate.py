"""`sa evaluate` trên cơ sở dữ liệu giả có sẵn dự báo ở các phiên cũ."""

import json
from collections.abc import Callable, Iterator
from datetime import date, datetime
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner, Result

from stock_analysis.adapters.storage.run_lock import FileRunLock
from stock_analysis.cli.app import app
from stock_analysis.pipeline import evaluate as evaluate_module
from stock_analysis.reporting.disclaimer import ENGLISH, VIETNAMESE
from tests.helpers.backtest_world import NOW, BacktestWorld
from tests.helpers.evaluation_world import build_template, copy_world, count, revise_close

COUNTS = ("scored", "pending", "unevaluable", "suspect", "superseded")
FIRST_RUN = {"scored": 12, "pending": 4, "unevaluable": 0, "suspect": 0, "superseded": 0}


@pytest.fixture(scope="module")
def template(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return build_template(tmp_path_factory.mktemp("cli_evaluate") / "template")


@pytest.fixture
def world(
    template: Path, tmp_path: Path, fixed_clock: Callable[[datetime], None]
) -> Iterator[BacktestWorld]:
    fixed_clock(NOW)
    found = copy_world(template, tmp_path / "world")
    yield found
    found.repository.close()


def sa(world: BacktestWorld, *args: str) -> Result:
    return CliRunner().invoke(app, [*args, "--config", str(world.config_file)])


def sa_json(world: BacktestWorld, *args: str) -> tuple[int, dict[str, Any]]:
    result = sa(world, *args, "--json")
    return result.exit_code, json.loads(result.stdout)


def test_the_json_frame_has_the_five_counts_and_the_disclaimer(world: BacktestWorld) -> None:
    code, payload = sa_json(world, "evaluate")

    assert (code, payload["status"], payload["errors"]) == (0, "ok", [])
    assert payload["run_id"]
    assert payload["evaluation"] == FIRST_RUN
    assert [item["symbol"] for item in payload["items"]] == ["AAA", "BBB"]
    for item in payload["items"]:
        assert set(COUNTS) <= set(item)
        assert item["status"] == "ok"
    assert sum(item["scored"] for item in payload["items"]) == 12
    assert payload["disclaimer"] == {"vi": VIETNAMESE, "en": ENGLISH}
    assert payload["data_day"] == "2020-04-29"  # 30/04 là ngày lễ
    assert Path(payload["report"]).exists()


def test_the_json_lists_what_is_still_waiting_with_its_reason(world: BacktestWorld) -> None:
    _, payload = sa_json(world, "evaluate")

    waiting = [row for item in payload["items"] for row in item["waiting"]]
    assert len(waiting) == 4
    assert {row["as_of"] for row in waiting} == {"2020-04-28"}
    assert all("chưa đáo hạn" in row["reason"] for row in waiting)


def test_the_screen_summarises_and_carries_the_disclaimer(world: BacktestWorld) -> None:
    result = sa(world, "evaluate")

    assert result.exit_code == 0
    assert "Đã chấm 12" in result.stdout
    assert "chờ dữ liệu 4" in result.stdout
    assert VIETNAMESE in result.stdout
    assert ENGLISH in result.stdout
    assert "run_id:" in result.stdout
    assert "Báo cáo:" in result.stdout


def test_running_again_scores_nothing_new(world: BacktestWorld) -> None:
    sa(world, "evaluate")
    before = count(world, "forecast_outcomes")

    code, payload = sa_json(world, "evaluate")

    assert code == 0
    assert payload["evaluation"]["scored"] == 0
    assert count(world, "forecast_outcomes") == before == 12


def test_date_chooses_the_day_used_to_decide_what_has_matured(world: BacktestWorld) -> None:
    code, payload = sa_json(world, "evaluate", "--date", "2020-02-14")

    assert code == 0
    assert payload["data_day"] == "2020-02-14"
    assert payload["evaluation"]["scored"] == 2  # chỉ h5 của dự báo 03/02, đích 10/02
    assert payload["evaluation"]["pending"] == 14


def test_symbols_limits_the_run(world: BacktestWorld) -> None:
    code, payload = sa_json(world, "evaluate", "--symbols", "bbb")

    assert code == 0
    assert [item["symbol"] for item in payload["items"]] == ["BBB"]
    assert payload["evaluation"]["scored"] == 6


def test_rescore_replaces_only_what_changed(world: BacktestWorld) -> None:
    sa(world, "evaluate")
    revise_close(world, "AAA", date(2020, 2, 14), 1.03)

    code, payload = sa_json(world, "evaluate", "--rescore")

    assert code == 0
    assert payload["evaluation"]["superseded"] == 5
    assert payload["evaluation"]["scored"] == 0
    assert count(world, "forecast_outcomes") == 17


def test_a_failing_symbol_makes_the_result_partial(
    world: BacktestWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    real = evaluate_module.score_forecast

    def flaky(forecast: Any, *args: Any, **kwargs: Any) -> Any:
        if forecast.symbol == "BBB":
            raise RuntimeError("hỏng giữa chừng")
        return real(forecast, *args, **kwargs)

    monkeypatch.setattr(evaluate_module, "score_forecast", flaky)

    code, payload = sa_json(world, "evaluate")

    assert (code, payload["status"]) == (1, "partial")
    [error] = payload["errors"]
    assert (error["symbol"], error["step"]) == ("BBB", "evaluate")
    assert "hỏng giữa chừng" in error["message"]
    assert payload["evaluation"]["scored"] == 6


def test_a_second_run_while_locked_exits_with_3(world: BacktestWorld) -> None:
    with FileRunLock(world.directory / "artifacts" / "run.lock").hold():
        result = sa(world, "evaluate")

    assert result.exit_code == 3
    assert "đang bị khóa" in result.stderr


def test_an_unknown_symbol_is_a_usage_error(world: BacktestWorld) -> None:
    result = sa(world, "evaluate", "--symbols", "ZZZ")

    assert result.exit_code == 2
