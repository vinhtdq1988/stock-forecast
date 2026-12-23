"""`sa run daily`, `sa run auto`, `sa schedule`, `sa health` với nguồn giả."""

import json
import subprocess
from collections.abc import Callable, Iterator, Sequence
from datetime import date, datetime, time
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner, Result

from stock_analysis.adapters.code_version import CodeVersion
from stock_analysis.adapters.storage.raw_store import FileRawStore
from stock_analysis.adapters.storage.run_lock import FileRunLock
from stock_analysis.adapters.storage.sqlite.repository import SqliteRepository
from stock_analysis.cli import composition
from stock_analysis.cli.app import app
from stock_analysis.cli.composition import AppContext
from stock_analysis.config.loader import load_config
from stock_analysis.core.calendar import TradingCalendar
from stock_analysis.pipeline.steps import PostStep, StepContext, StepOutcome
from stock_analysis.reporting.disclaimer import ENGLISH, VIETNAMESE
from tests.helpers.clock import VIETNAM, FakeClock
from tests.helpers.pipeline_world import ROOT, SYMBOLS, World
from tests.helpers.scripted_source import ScriptedSource, backup_source, shell_world

FRIDAY, MONDAY = date(2024, 6, 28), date(2024, 7, 1)


def at(day: date, hour: int, minute: int = 0) -> datetime:
    return datetime.combine(day, time(hour, minute), VIETNAM)


def sa(config: Path, *args: str) -> Result:
    return CliRunner().invoke(app, [*args, "--config", str(config)])


def sa_json(config: Path, *args: str) -> tuple[int, dict[str, Any]]:
    result = sa(config, *args, "--json")
    return result.exit_code, json.loads(result.stdout)


class FakeSystem:
    """Thay `schtasks.exe` trong composition."""

    def __init__(self) -> None:
        self.task: bytes | None = None

    def __call__(self, arguments: Sequence[str]) -> subprocess.CompletedProcess[str]:
        command = arguments[0]
        if command == "/Create":
            self.task = Path(arguments[arguments.index("/XML") + 1]).read_bytes()
        elif command == "/Delete":
            found, self.task = self.task is not None, None
            return subprocess.CompletedProcess([], 0 if found else 1, "", "")
        elif command == "/Query":
            if self.task is None:
                return subprocess.CompletedProcess([], 1, "", "không có")
            return subprocess.CompletedProcess([], 0, self.task.decode("utf-16"), "")
        return subprocess.CompletedProcess([], 0, "", "")


@pytest.fixture
def source(
    temp_config: Path,
    workdir: Path,
    tmp_path: Path,
    clock: FakeClock,
    fixed_clock: Callable[[datetime], None],
    monkeypatch: pytest.MonkeyPatch,
) -> Iterator[ScriptedSource]:
    """Nguồn giả cho mọi lệnh; đồng hồ ở tối thứ Sáu 28/06/2024."""
    fixed_clock(at(FRIDAY, 22))
    config = load_config(temp_config, base_dir=ROOT, env={})
    store = FileRawStore(workdir / "raw")
    shell = World(
        directory=workdir,
        config=config,
        repository=SqliteRepository(workdir / "unused.sqlite"),
        store=store,
        source=None,  # type: ignore[arg-type]  # cố ý không có nguồn giá
        clock=clock,
        calendar=TradingCalendar.from_yaml(ROOT / "config" / "holidays_vn.yaml"),
    )
    fake = ScriptedSource(shell, tmp_path / "files")
    monkeypatch.setattr(AppContext, "data_source", lambda self, source_id=None: fake)
    monkeypatch.setattr(composition, "run_schtasks", FakeSystem())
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


def test_daily_uses_the_backup_source_when_the_primary_fails(
    temp_config: Path, source: ScriptedSource, backup: ScriptedSource
) -> None:
    source.fail(FRIDAY)
    backup.publish(FRIDAY)

    code, payload = sa_json(temp_config, "run", "daily", "--date", "2024-06-28")

    assert (code, payload["status"], payload["errors"]) == (0, "ok", [])
    forecasts = [item for item in payload["items"] if "horizon" in item]
    assert len(forecasts) == 10
    assert backup.calls == 1


def test_daily_still_waits_when_the_primary_is_only_not_published(
    temp_config: Path, source: ScriptedSource, backup: ScriptedSource
) -> None:
    backup.publish(FRIDAY)

    sa_json(temp_config, "run", "daily", "--date", "2024-06-28")

    assert backup.calls == 0


def test_daily_gives_ten_live_forecasts_and_the_disclaimer(
    temp_config: Path, source: ScriptedSource
) -> None:
    source.publish(FRIDAY)

    code, payload = sa_json(temp_config, "run", "daily", "--date", "2024-06-28")

    assert (code, payload["status"], payload["errors"]) == (0, "ok", [])
    forecasts = [item for item in payload["items"] if "horizon" in item]
    assert sorted((f["symbol"], f["horizon"]) for f in forecasts) == sorted(
        (symbol, horizon) for symbol in SYMBOLS for horizon in ("h5", "h20")
    )
    assert all(f["live_eligible"] for f in forecasts)
    assert payload["disclaimer"] == {"vi": VIETNAMESE, "en": ENGLISH}


def test_daily_reports_the_evaluation_summary(temp_config: Path, source: ScriptedSource) -> None:
    source.publish(FRIDAY)

    code, payload = sa_json(temp_config, "run", "daily", "--date", "2024-06-28")
    screen = sa(temp_config, "run", "daily", "--date", "2024-06-28")

    assert code == 0
    assert payload["evaluation"] == {
        "scored": 0,
        "pending": 10,
        "unevaluable": 0,
        "suspect": 0,
        "superseded": 0,
    }
    # Lần chạy thứ hai lưu thêm 10 dự báo nên có 20 dự báo đang chờ.
    assert "Đã chấm 0 dự báo, chờ dữ liệu 20" in screen.stdout


def test_auto_reports_the_evaluation_summary(
    temp_config: Path, source: ScriptedSource, clock: FakeClock
) -> None:
    source.publish(FRIDAY)
    clock.set(at(FRIDAY, 22, 30))

    code, payload = sa_json(temp_config, "run", "auto")

    assert (code, payload["status"]) == (0, "ok")
    assert payload["evaluation"]["pending"] == 10


def test_a_failing_evaluation_is_a_warning_not_a_failure(
    temp_config: Path, source: ScriptedSource, monkeypatch: pytest.MonkeyPatch
) -> None:
    code_is(monkeypatch, dirty=False)
    source.publish(FRIDAY)

    def broken(*args: Any, **kwargs: Any) -> None:
        raise RuntimeError("chấm điểm hỏng giả")

    monkeypatch.setattr("stock_analysis.pipeline.daily.run_evaluate", broken)

    code, payload = sa_json(temp_config, "run", "daily", "--date", "2024-06-28")

    assert (code, payload["status"], payload["errors"]) == (0, "ok", [])
    assert "evaluation" not in payload
    [warning] = payload["warnings"]
    assert "Chấm điểm không chạy được" in warning
    assert "chấm điểm hỏng giả" in warning
    assert len([i for i in payload["items"] if "horizon" in i]) == 10


def test_a_failing_post_step_is_a_warning_naming_the_step_not_a_failure(
    temp_config: Path, source: ScriptedSource, monkeypatch: pytest.MonkeyPatch
) -> None:
    code_is(monkeypatch, dirty=False)
    source.publish(FRIDAY)

    def broken(context: StepContext) -> StepOutcome:
        raise RuntimeError("tái học hỏng giả")

    monkeypatch.setattr(AppContext, "post_steps", lambda self: [PostStep("learn", broken)])

    code, payload = sa_json(temp_config, "run", "daily", "--date", "2024-06-28")
    screen = sa(temp_config, "run", "daily", "--date", "2024-06-28")

    assert (code, payload["status"], payload["errors"]) == (0, "ok", [])
    [warning] = payload["warnings"]
    assert "learn" in warning
    assert "tái học hỏng giả" in warning
    assert len([i for i in payload["items"] if "horizon" in i]) == 10
    assert screen.exit_code == 0
    assert "Cảnh báo: Bước phụ learn lỗi" in screen.output


def code_is(monkeypatch: pytest.MonkeyPatch, *, dirty: bool) -> None:
    monkeypatch.setattr(
        composition,
        "read_code_version",
        lambda directory: CodeVersion(commit="abc1234", dirty=dirty),
    )


def test_daily_warns_when_live_forecasts_come_from_uncommitted_code(
    temp_config: Path, source: ScriptedSource, monkeypatch: pytest.MonkeyPatch
) -> None:
    code_is(monkeypatch, dirty=True)
    source.publish(FRIDAY)

    code, payload = sa_json(temp_config, "run", "daily", "--date", "2024-06-28")

    assert (code, payload["status"]) == (0, "ok")
    [warning] = payload["warnings"]
    assert "code chưa commit" in warning
    assert "không truy ngược được" in warning


def test_the_screen_shows_the_warning_of_daily(
    temp_config: Path, source: ScriptedSource, monkeypatch: pytest.MonkeyPatch
) -> None:
    code_is(monkeypatch, dirty=True)
    source.publish(FRIDAY)

    screen = sa(temp_config, "run", "daily", "--date", "2024-06-28")

    assert "Cảnh báo: code chưa commit" in screen.output


def test_auto_warns_when_live_forecasts_come_from_uncommitted_code(
    temp_config: Path, source: ScriptedSource, clock: FakeClock, monkeypatch: pytest.MonkeyPatch
) -> None:
    code_is(monkeypatch, dirty=True)
    source.publish(FRIDAY)
    clock.set(at(FRIDAY, 22, 30))

    code, payload = sa_json(temp_config, "run", "auto")

    assert (code, payload["status"]) == (0, "ok")
    [warning] = payload["warnings"]
    assert "code chưa commit" in warning


def test_daily_with_committed_code_has_no_warning(
    temp_config: Path, source: ScriptedSource, monkeypatch: pytest.MonkeyPatch
) -> None:
    code_is(monkeypatch, dirty=False)
    source.publish(FRIDAY)

    _, payload = sa_json(temp_config, "run", "daily", "--date", "2024-06-28")

    assert "warnings" not in payload


def test_daily_without_a_file_fails_and_says_why(temp_config: Path, source: ScriptedSource) -> None:
    code, payload = sa_json(temp_config, "run", "daily", "--date", "2024-06-28")

    assert (code, payload["status"]) == (3, "failed")
    assert "Chưa có file" in payload["errors"][0]["message"]


def test_a_symbol_without_a_price_makes_daily_partial(
    temp_config: Path, source: ScriptedSource
) -> None:
    source.publish(FRIDAY, missing=[("VNM", FRIDAY)])

    code, payload = sa_json(temp_config, "run", "daily", "--date", "2024-06-28")

    assert (code, payload["status"]) == (1, "partial")
    assert [e["symbol"] for e in payload["errors"]] == ["VNM"]


def test_auto_waits_for_the_source_then_finishes_then_has_nothing_to_do(
    temp_config: Path, source: ScriptedSource, clock: FakeClock
) -> None:
    waiting_code, waiting = sa_json(temp_config, "run", "auto")
    source.publish(FRIDAY)
    clock.set(at(FRIDAY, 22, 30))
    done_code, done = sa_json(temp_config, "run", "auto")
    clock.set(at(date(2024, 6, 29), 10))
    idle_code, idle = sa_json(temp_config, "run", "auto")

    assert (waiting_code, waiting["status"]) == (0, "ok")
    assert waiting["items"][0]["action"] == "run"
    assert "Chưa có file" in waiting["items"][0]["reason"]
    assert (done_code, done["status"]) == (0, "ok")
    assert len([i for i in done["items"] if "horizon" in i]) == 10
    assert (idle_code, idle["items"][0]["action"]) == (0, "exit")
    assert "đã xong" in idle["items"][0]["reason"]


def test_a_missed_session_is_recorded_and_returns_a_failure(
    temp_config: Path, source: ScriptedSource, clock: FakeClock
) -> None:
    clock.set(at(MONDAY, 9, 30))

    code, payload = sa_json(temp_config, "run", "auto")

    assert (code, payload["status"]) == (3, "failed")
    assert payload["items"][0]["action"] == "missed"
    assert "Bị lỡ" in payload["errors"][0]["message"]


def test_a_second_run_while_locked_exits_with_3(
    temp_config: Path, source: ScriptedSource, workdir: Path
) -> None:
    source.publish(FRIDAY)

    with FileRunLock(workdir / "artifacts" / "run.lock").hold():
        daily = sa(temp_config, "run", "daily", "--date", "2024-06-28")
        auto = sa(temp_config, "run", "auto")

    assert (daily.exit_code, auto.exit_code) == (3, 3)
    assert "đang bị khóa" in daily.stderr + auto.stderr


def test_schedule_install_status_and_remove(
    temp_config: Path, source: ScriptedSource, workdir: Path
) -> None:
    installed_code, installed = sa_json(temp_config, "schedule", "install")
    status_code, status = sa_json(temp_config, "schedule", "status")
    sa_json(temp_config, "schedule", "install")
    removed_code, _ = sa_json(temp_config, "schedule", "remove")
    after_code, after = sa_json(temp_config, "schedule", "status")

    assert (installed_code, installed["status"]) == (0, "ok")
    assert (status_code, status["items"][0]["installed"]) == (0, True)
    assert (removed_code, after_code, after["items"][0]["installed"]) == (0, 0, False)
    repository = SqliteRepository(workdir / "db" / "stock_analysis.sqlite")
    try:
        rows = repository.list_runs(step="schedule_install")
    finally:
        repository.close()
    assert [(r.symbol, r.status) for r in rows] == [("*", "ok")]  # chỉ lần cài đầu


def test_schedule_install_from_the_wrong_directory_is_a_usage_error(
    temp_config: Path, source: ScriptedSource, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)

    result = sa(temp_config, "schedule", "install")

    assert result.exit_code == 2


def test_health_lists_a_missed_session_and_exits_with_1(
    temp_config: Path, source: ScriptedSource, clock: FakeClock
) -> None:
    assert sa(temp_config, "schedule", "install").exit_code == 0
    clock.set(at(MONDAY, 10))

    code, payload = sa_json(temp_config, "health")

    assert (code, payload["status"]) == (1, "partial")
    sessions = [item for item in payload["items"] if item["kind"] == "session"]
    assert [(s["session"], s["status"], s["missed"]) for s in sessions] == [
        ("2024-06-28", "failed", True)
    ]
    assert payload["errors"][0]["date"] == "2024-06-28"
    assert "Không có lần chạy nào" in payload["errors"][0]["message"]


def test_health_is_clean_after_a_complete_session(
    temp_config: Path, source: ScriptedSource, clock: FakeClock
) -> None:
    source.publish(FRIDAY)
    assert sa(temp_config, "schedule", "install").exit_code == 0
    assert sa(temp_config, "run", "auto").exit_code == 0
    clock.set(at(MONDAY, 10))

    code, payload = sa_json(temp_config, "health")
    since_code, since = sa_json(temp_config, "health", "--since", "2024-06-27")

    assert (code, payload["status"], payload["errors"]) == (0, "ok", [])
    summary = payload["items"][0]
    assert summary["kind"] == "summary"
    assert summary["latest_data"] == "2024-06-28"
    assert summary["raw_bytes"] > 0
    # `run auto` chạy cả bước phụ `monitor` và `report` sau khi lưu dự báo.
    assert summary["last_run"]["step"] in {"daily", "analyze", "monitor", "report"}
    assert [(i["session"], i["status"]) for i in payload["items"][1:]] == [
        ("2024-06-28", "complete")
    ]
    # Từ 27/06 chưa có lần chạy nào, nên phiên đó bị lỡ.
    assert since_code == 1
    assert [i["session"] for i in since["items"][1:]] == ["2024-06-27", "2024-06-28"]


def test_health_text_output_names_each_session(
    temp_config: Path, source: ScriptedSource, clock: FakeClock
) -> None:
    sa(temp_config, "schedule", "install")
    clock.set(at(MONDAY, 10))

    result = sa(temp_config, "health")

    assert result.exit_code == 1
    assert "2024-06-28" in result.stdout
    assert "bị lỡ" in result.stdout.lower()
