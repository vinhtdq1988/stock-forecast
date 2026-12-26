"""`sa backtest` và `sa report` trên dữ liệu giả."""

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
MONTH = ["--from", "2020-01-01", "--to", "2020-01-31"]


def sa(world: BacktestWorld, *args: str, input_text: str | None = None) -> Result:
    return CliRunner().invoke(app, [*args, "--config", str(world.config_file)], input=input_text)


def sa_json(world: BacktestWorld, *args: str) -> tuple[int, dict[str, Any]]:
    result = sa(world, *args, "--json")
    return result.exit_code, json.loads(result.stdout)


@pytest.fixture
def world(tmp_path: Path, fixed_clock: Callable[[datetime], None]) -> BacktestWorld:
    fixed_clock(NOW)
    found = create_backtest_world(tmp_path / "world")
    found.repository.close()
    return found


def runs(world: BacktestWorld) -> int:
    count = len(world.repository.list_backtest_runs())
    world.repository.close()
    return count


def opened(world: BacktestWorld) -> list[str]:
    found = [usage.window_id for usage in world.repository.list_holdout_usage()]
    world.repository.close()
    return found


def test_without_registered_thresholds_the_backtest_is_refused(world: BacktestWorld) -> None:
    code, payload = sa_json(world, "backtest")

    assert code == 2
    assert "sa experiment new" in payload["errors"][0]["message"]
    assert runs(world) == 0


def test_a_run_prints_the_result_and_sa_report_prints_it_again(world: BacktestWorld) -> None:
    assert sa(world, *NEW).exit_code == 0

    code, payload = sa_json(world, "backtest")

    assert code == 0, payload
    assert payload["disclaimer"]["vi"]
    [item] = payload["items"]
    assert item["experiment_id"] == "exploration"
    assert item["windows"] == ["2020-01", "2020-02"]
    assert set(item["verdicts"]) == {"h5", "h20"}
    assert Path(item["report_path"]).is_file()

    again = sa(world, "report", "--run-id", item["run_id"])
    assert again.exit_code == 0
    assert "## 1. Kết luận" in again.stdout
    assert "## 9. Tuyên bố miễn trừ" in again.stdout
    code, printed = sa_json(world, "report", "--run-id", item["run_id"])
    assert printed["items"][0]["metrics"]["result_hash"] == item["result_hash"]
    assert printed["disclaimer"]["en"]


def test_the_console_shows_hit_rate_with_coverage_and_base_rate(world: BacktestWorld) -> None:
    assert sa(world, *NEW).exit_code == 0

    result = sa(world, "backtest", *MONTH)

    assert result.exit_code == 0
    for line in result.stdout.splitlines():
        if "đúng hướng" in line:
            assert "độ phủ" in line
            assert "tỷ lệ nền" in line
    assert "đúng hướng" in result.stdout
    assert "không phải khuyến nghị đầu tư" in result.stdout


def test_report_of_an_unknown_run_is_refused(world: BacktestWorld) -> None:
    result = sa(world, "report", "--run-id", "khong-co")

    assert result.exit_code == 2
    assert "Không có lần backtest" in result.output


def test_the_holdout_needs_a_named_experiment_and_a_confirmation(world: BacktestWorld) -> None:
    assert sa(world, *NEW).exit_code == 0

    assert sa(world, "backtest", "--open-holdout", "--yes").exit_code == 2
    refused = sa(world, "backtest", "--experiment", "phase1", "--open-holdout", input_text="n\n")
    assert refused.exit_code == 2
    assert "2020-03" in refused.output
    assert opened(world) == []

    accepted = sa(world, "backtest", "--experiment", "phase1", "--open-holdout", input_text="y\n")
    assert accepted.exit_code == 0, accepted.output
    assert opened(world) == ["2020-03"]
    with_yes = sa(world, "backtest", "--experiment", "phase1", "--open-holdout", "--yes")
    assert with_yes.exit_code == 0
    assert opened(world) == ["2020-03", "2020-04"]


def test_without_an_answer_the_window_stays_closed(world: BacktestWorld) -> None:
    assert sa(world, *NEW).exit_code == 0

    result = sa(world, "backtest", "--experiment", "phase1", "--open-holdout", input_text="")

    assert result.exit_code == 2, result.output
    assert "--yes" in result.output
    assert opened(world) == []


def test_changed_thresholds_stop_a_named_experiment_but_not_exploration(
    world: BacktestWorld,
) -> None:
    assert sa(world, *NEW).exit_code == 0
    world.reload(aggregator={"p_min": 0.45})

    code, payload = sa_json(world, "backtest", "--experiment", "phase1")

    assert code == 2
    assert "aggregator.p_min" in payload["errors"][0]["message"]
    code, payload = sa_json(world, "backtest", *MONTH)
    assert code == 0, payload
    report = Path(payload["items"][0]["report_path"]).read_text(encoding="utf-8")
    assert "aggregator.p_min" in report


def overlay_file(world: BacktestWorld, p_min: float = 0.5) -> str:
    path = world.directory / f"phu-{p_min}.yaml"
    path.write_text(f"aggregator: {{p_min: {p_min}}}\n", encoding="utf-8")
    return str(path)


def test_an_overlay_is_measured_next_to_the_current_champion(world: BacktestWorld) -> None:
    overlay = overlay_file(world)
    assert sa(world, *NEW, "--overlay", overlay).exit_code == 0
    named = ["backtest", "--experiment", "phase1", "--overlay", overlay]

    code, payload = sa_json(world, *named)

    assert code == 0, payload
    [run] = world.repository.list_backtest_runs()
    champion = world.context().model_spec_version
    world.repository.close()
    comparison = run.metrics["comparison"]
    assert run.model_spec_version != champion
    assert comparison["champion_spec"] == champion
    assert comparison["n_variants_total"] == run.metrics["n_variants_total"]
    assert comparison["threshold"] == pytest.approx(0.05 / (comparison["n_variants_total"] * 2))
    assert set(comparison["horizons"]) == {"h5", "h20"}
    for found in comparison["horizons"].values():
        assert found["sessions"] > 0
        # File phủ chỉ đổi ngưỡng gắn nhãn, không đổi xác suất, nên Brier hai bên bằng nhau.
        assert found["improvement"] == pytest.approx(0)
        assert found["significant"] is False
    assert payload["items"][0]["comparison"] == comparison
    assert opened(world) == []
    assert champion in sa(world, *named).stdout


@pytest.mark.parametrize(
    ("arguments", "reason"),
    [
        (["--experiment", "phase1", "--overlay", "KHAC"], "đã đăng ký"),
        (["--overlay", "DUNG"], "exploration"),
        (["--experiment", "phase1", "--overlay", "DUNG", "--open-holdout", "--yes"], "--overlay"),
        (["--experiment", "phase1", "--overlay", "DUNG", "--ablation"], "--overlay"),
        (["--experiment", "phase1", "--overlay", "GOC"], "champion"),
    ],
)
def test_a_wrong_overlay_run_is_refused_and_leaves_no_trace(
    world: BacktestWorld, arguments: list[str], reason: str
) -> None:
    files = {
        "DUNG": overlay_file(world),
        "KHAC": overlay_file(world, 0.45),
        "GOC": overlay_file(world, 0.4),
    }
    registered = files["GOC"] if "GOC" in arguments else files["DUNG"]
    assert sa(world, *NEW, "--overlay", registered).exit_code == 0

    result = sa(world, "backtest", *(files.get(part, part) for part in arguments))

    assert result.exit_code == 2, result.output
    assert reason in result.output
    assert runs(world) == 0
    assert opened(world) == []


@pytest.mark.parametrize(
    ("arguments", "reason"),
    [
        (["--from", "2020-01-15"], "Mốc hợp lệ cho --from"),
        (["--to", "2020-01-30"], "Mốc hợp lệ cho --from"),
        (["--from", "2020-02-01", "--to", "2020-03-31"], "còn khóa"),
        (
            ["--experiment", "phase1", "--open-holdout", "--yes", "--from", "2020-01-01"],
            "không dùng cùng",
        ),
        (
            ["--experiment", "thang-mot", "--from", "2020-02-01", "--to", "2020-02-29"],
            "thí nghiệm mới",
        ),
    ],
)
def test_bad_ranges_are_refused(world: BacktestWorld, arguments: list[str], reason: str) -> None:
    assert sa(world, *NEW).exit_code == 0
    region = [*NEW[:3], "thang-mot", *NEW[4:], "--data-region", "2020-01"]
    assert sa(world, *region).exit_code == 0

    result = sa(world, "backtest", *arguments)

    assert result.exit_code == 2, result.output
    assert reason in result.output
    assert runs(world) == 0
    assert opened(world) == []
