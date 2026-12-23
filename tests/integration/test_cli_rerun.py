"""`sa rerun`: chạy bù một khoảng ngày bằng lệnh, với nguồn giả."""

import json
from collections.abc import Callable, Iterator
from datetime import date, datetime, time
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner, Result

from stock_analysis.adapters.storage.raw_store import FileRawStore
from stock_analysis.adapters.storage.run_lock import FileRunLock
from stock_analysis.adapters.storage.sqlite.repository import SqliteRepository
from stock_analysis.cli.app import app
from stock_analysis.cli.composition import AppContext
from stock_analysis.config.loader import load_config
from stock_analysis.core.calendar import TradingCalendar
from stock_analysis.pipeline.steps import PostStep, StepContext, StepOutcome
from stock_analysis.reporting.disclaimer import ENGLISH, VIETNAMESE
from tests.helpers.clock import VIETNAM, FakeClock
from tests.helpers.pipeline_world import ROOT, World
from tests.helpers.scripted_source import ScriptedSource, backup_source, shell_world

THURSDAY, FRIDAY, MONDAY = date(2024, 6, 27), date(2024, 6, 28), date(2024, 7, 1)


def at(day: date, hour: int = 22) -> datetime:
    return datetime.combine(day, time(hour), VIETNAM)


def sa(config: Path, *args: str) -> Result:
    return CliRunner().invoke(app, [*args, "--config", str(config)])


def sa_json(config: Path, *args: str) -> tuple[int, dict[str, Any]]:
    result = sa(config, *args, "--json")
    return result.exit_code, json.loads(result.stdout)


@pytest.fixture
def source(
    temp_config: Path,
    workdir: Path,
    tmp_path: Path,
    clock: FakeClock,
    fixed_clock: Callable[[datetime], None],
    monkeypatch: pytest.MonkeyPatch,
) -> Iterator[ScriptedSource]:
    """Nguồn giả cho mọi lệnh; đồng hồ ở tối thứ Hai 01/07/2024, sau cả hai phiên cần chạy bù."""
    fixed_clock(at(MONDAY))
    config = load_config(temp_config, base_dir=ROOT, env={})
    shell = World(
        directory=workdir,
        config=config,
        repository=SqliteRepository(workdir / "unused.sqlite"),
        store=FileRawStore(workdir / "raw"),
        source=None,  # type: ignore[arg-type]  # cố ý không có nguồn giá
        clock=clock,
        calendar=TradingCalendar.from_yaml(ROOT / "config" / "holidays_vn.yaml"),
    )
    fake = ScriptedSource(shell, tmp_path / "files")
    monkeypatch.setattr(AppContext, "data_source", lambda self, source_id=None: fake)
    yield fake
    shell.repository.close()


@pytest.fixture
def backup(
    source: ScriptedSource,
    temp_config: Path,
    workdir: Path,
    tmp_path: Path,
    clock: FakeClock,
    monkeypatch: pytest.MonkeyPatch,
) -> Iterator[ScriptedSource]:
    """Nguồn dự phòng giả đứng sau nguồn chính (`source`)."""
    shell = shell_world(temp_config, workdir, clock)
    fake = backup_source(shell, tmp_path / "backup-files")
    monkeypatch.setattr(AppContext, "fallback_sources", lambda self: [fake])
    yield fake
    shell.repository.close()


def test_rerun_uses_the_backup_source_for_a_day_the_primary_fails(
    temp_config: Path, source: ScriptedSource, backup: ScriptedSource
) -> None:
    source.fail(THURSDAY)
    backup.publish(THURSDAY)
    source.publish(FRIDAY)

    code, payload = sa_json(
        temp_config, "rerun", "--from", "2024-06-27", "--to", "2024-06-28", "--symbols", "MBB,VNM"
    )

    assert (code, payload["status"], payload["errors"]) == (0, "ok", [])
    assert [item["session"] for item in payload["items"]] == ["2024-06-27", "2024-06-28"]
    assert backup.calls == 1


def test_rerun_gives_one_item_per_day_the_disclaimer_and_no_live_forecast(
    temp_config: Path, source: ScriptedSource
) -> None:
    source.publish(THURSDAY)
    source.publish(FRIDAY)

    code, payload = sa_json(
        temp_config, "rerun", "--from", "2024-06-27", "--to", "2024-06-28", "--symbols", "MBB,VNM"
    )

    assert (code, payload["status"], payload["errors"]) == (0, "ok", [])
    assert [item["session"] for item in payload["items"]] == ["2024-06-27", "2024-06-28"]
    assert all(item["status"] == "ok" and item["forecasts"] == 4 for item in payload["items"])
    assert len({item["run_id"] for item in payload["items"]}) == 2
    assert payload["disclaimer"] == {"vi": VIETNAMESE, "en": ENGLISH}


def test_a_day_without_a_file_makes_the_exit_code_partial(
    temp_config: Path, source: ScriptedSource
) -> None:
    source.publish(FRIDAY)

    code, payload = sa_json(
        temp_config, "rerun", "--from", "2024-06-27", "--to", "2024-06-28", "--symbols", "MBB"
    )

    assert (code, payload["status"]) == (1, "partial")
    [error] = payload["errors"]
    assert error["date"] == "2024-06-27"
    assert "Chưa có file" in error["message"]


def test_a_range_without_any_forecast_fails(temp_config: Path, source: ScriptedSource) -> None:
    code, payload = sa_json(temp_config, "rerun", "--from", "2024-06-28", "--to", "2024-06-28")

    assert (code, payload["status"]) == (3, "failed")


def test_the_screen_shows_the_days_and_the_disclaimer(
    temp_config: Path, source: ScriptedSource
) -> None:
    source.publish(FRIDAY)

    screen = sa(
        temp_config, "rerun", "--from", "2024-06-28", "--to", "2024-06-28", "--symbols", "MBB"
    )

    assert screen.exit_code == 0
    assert "Phiên 2024-06-28: ok" in screen.stdout
    assert VIETNAMESE in screen.stdout


def test_a_range_beyond_the_latest_session_is_a_usage_error(
    temp_config: Path, source: ScriptedSource
) -> None:
    code, payload = sa_json(temp_config, "rerun", "--from", "2024-06-28", "--to", "2024-07-02")

    assert (code, payload["status"]) == (2, "failed")
    assert "phiên gần nhất" in payload["errors"][0]["message"]


def test_an_unknown_step_is_a_usage_error_naming_the_valid_ones(
    temp_config: Path, source: ScriptedSource
) -> None:
    code, payload = sa_json(
        temp_config, "rerun", "--from", "2024-06-28", "--to", "2024-06-28", "--steps", "deploy"
    )

    assert code == 2
    message = payload["errors"][0]["message"]
    assert "deploy" in message
    assert "ingest" in message


def test_the_selected_steps_are_the_only_ones_that_run(
    temp_config: Path, source: ScriptedSource
) -> None:
    source.publish(FRIDAY)

    code, payload = sa_json(
        temp_config,
        "rerun",
        "--from",
        "2024-06-28",
        "--to",
        "2024-06-28",
        "--steps",
        "ingest,quality,adjust",
        "--symbols",
        "MBB",
    )

    assert code == 0
    assert payload["items"][0]["forecasts"] == 0


def test_a_failing_monitor_in_the_latest_session_is_only_a_warning(
    temp_config: Path, source: ScriptedSource, clock: FakeClock, monkeypatch: pytest.MonkeyPatch
) -> None:
    clock.set(at(FRIDAY))  # phiên gần nhất là thứ Sáu
    source.publish(FRIDAY)

    def broken(context: StepContext) -> StepOutcome:
        raise RuntimeError("giám sát hỏng giả")

    monkeypatch.setattr(AppContext, "post_steps", lambda self: [PostStep("monitor", broken)])

    code, payload = sa_json(
        temp_config, "rerun", "--from", "2024-06-28", "--to", "2024-06-28", "--symbols", "MBB"
    )

    assert (code, payload["status"]) == (0, "ok")
    assert "monitor" in payload["warnings"][0]
    assert "giám sát hỏng giả" in payload["warnings"][0]


def test_the_run_lock_is_held_for_the_whole_range(
    temp_config: Path, source: ScriptedSource, workdir: Path
) -> None:
    source.publish(FRIDAY)
    lock = FileRunLock(workdir / "artifacts" / "run.lock")

    with lock.hold():
        code, payload = sa_json(temp_config, "rerun", "--from", "2024-06-28", "--to", "2024-06-28")

    assert (code, payload["status"]) == (3, "failed")
    assert source.fetches == []


def test_the_lock_is_released_when_the_command_ends(
    temp_config: Path, source: ScriptedSource, workdir: Path
) -> None:
    source.publish(FRIDAY)
    sa(temp_config, "rerun", "--from", "2024-06-28", "--to", "2024-06-28", "--symbols", "MBB")

    with FileRunLock(workdir / "artifacts" / "run.lock").hold():
        pass
