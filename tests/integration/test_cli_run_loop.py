"""`sa run loop`: chu kỳ đầu ghi mốc cài đặt, mỗi chu kỳ mở lại cấu hình, phiên bị lỡ vẫn được thấy
(SC-006)."""

import json
from collections.abc import Callable, Iterator
from datetime import date, datetime, time
from pathlib import Path
from typing import Any

import pytest
import yaml
from typer.testing import CliRunner, Result

from stock_analysis.adapters.notifier.telegram import TelegramNotifier
from stock_analysis.adapters.storage.raw_store import FileRawStore
from stock_analysis.adapters.storage.sqlite.repository import SqliteRepository
from stock_analysis.cli.app import app
from stock_analysis.cli.commands.run import run_loop_cycle
from stock_analysis.cli.composition import AppContext
from stock_analysis.config.loader import load_config
from stock_analysis.core.calendar import TradingCalendar
from stock_analysis.core.notification import Message
from stock_analysis.logging_setup import clear_secret_values
from stock_analysis.pipeline.analyze import _Analysis
from stock_analysis.pipeline.health import INSTALL_STEP
from tests.helpers.clock import VIETNAM, FakeClock
from tests.helpers.pipeline_world import ROOT, World
from tests.helpers.scripted_source import ScriptedSource

FRIDAY, MONDAY = date(2024, 6, 28), date(2024, 7, 1)


def at(day: date, hour: int, minute: int = 0) -> datetime:
    return datetime.combine(day, time(hour, minute), VIETNAM)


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
    """Nguồn giả cho mọi lệnh; đồng hồ ở tối thứ Sáu 28/06/2024; không có biến sao lưu."""
    fixed_clock(at(FRIDAY, 22))
    monkeypatch.delenv("RESTIC_REPOSITORY", raising=False)
    monkeypatch.delenv("RESTIC_PASSWORD", raising=False)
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


def cycle_of(payload: dict[str, Any]) -> dict[str, Any]:
    """Phần tử `cycle` duy nhất trong `items` (các dự báo của phiên đứng sau nó)."""
    [cycle] = [item for item in payload["items"] if item.get("kind") == "cycle"]
    return cycle


def install_rows(workdir: Path) -> int:
    repository = SqliteRepository(workdir / "db" / "stock_analysis.sqlite")
    try:
        return len(repository.list_runs(step=INSTALL_STEP))
    finally:
        repository.close()


def test_once_on_an_empty_database_runs_a_cycle_and_marks_the_first_install(
    temp_config: Path, source: ScriptedSource, workdir: Path
) -> None:
    source.publish(FRIDAY)

    code, payload = sa_json(temp_config, "run", "loop", "--once")

    assert (code, payload["status"]) == (0, "ok")
    cycle = cycle_of(payload)
    assert cycle["auto"]["action"] == "run"
    assert cycle["monitor"] is not None
    assert cycle["backup"] is None
    assert cycle["failures"] == {}
    assert payload["disclaimer"]["vi"]
    assert install_rows(workdir) == 1


def post_step_rows(workdir: Path) -> dict[str, str]:
    """Trạng thái dòng `pipeline_runs` của các bước phụ `monitor` và `report` do `run_auto` gọi."""
    repository = SqliteRepository(workdir / "db" / "stock_analysis.sqlite")
    try:
        return {
            step: row.status
            for step in ("monitor", "report")
            for row in repository.list_runs(step=step)
            if row.trigger == "auto"
        }
    finally:
        repository.close()


def test_once_runs_monitor_and_report_as_post_steps_and_writes_the_daily_report(
    temp_config: Path, source: ScriptedSource, workdir: Path
) -> None:
    source.publish(FRIDAY)

    code, payload = sa_json(temp_config, "run", "loop", "--once")

    assert (code, payload["status"]) == (0, "ok")
    assert post_step_rows(workdir) == {"monitor": "ok", "report": "ok"}
    folder = workdir / "artifacts" / "reports" / "daily" / FRIDAY.isoformat()
    assert (folder / "vi" / "report.md").is_file()
    assert (folder / "en" / "report.html").is_file()


def test_run_auto_from_the_cli_runs_the_report_step_too(
    temp_config: Path, source: ScriptedSource, workdir: Path
) -> None:
    source.publish(FRIDAY)

    code, payload = sa_json(temp_config, "run", "auto")

    assert (code, payload["status"]) == (0, "ok")
    assert post_step_rows(workdir) == {"monitor": "ok", "report": "ok"}


def test_a_second_cycle_does_not_mark_the_install_again(
    temp_config: Path, source: ScriptedSource, workdir: Path
) -> None:
    sa(temp_config, "run", "loop", "--once")
    sa(temp_config, "run", "loop", "--once")

    assert install_rows(workdir) == 1


def test_each_cycle_reads_the_config_again(
    temp_config: Path, source: ScriptedSource, workdir: Path
) -> None:
    first = run_loop_cycle(temp_config)
    override = yaml.safe_load(temp_config.read_text(encoding="utf-8"))
    override["schedule"] = {"retry_minutes": 7}
    temp_config.write_text(yaml.safe_dump(override), encoding="utf-8")

    second = run_loop_cycle(temp_config)

    assert first.retry_minutes != 7
    assert second.retry_minutes == 7


def test_the_scheduled_backup_without_a_repository_is_a_partial_failure_naming_it(
    temp_config: Path, source: ScriptedSource
) -> None:
    source.publish(FRIDAY)
    override = yaml.safe_load(temp_config.read_text(encoding="utf-8"))
    override["backup"] = {"enabled": True}
    temp_config.write_text(yaml.safe_dump(override), encoding="utf-8")

    code, payload = sa_json(temp_config, "run", "loop", "--once")

    assert (code, payload["status"]) == (1, "partial")
    cycle = cycle_of(payload)
    assert set(cycle["failures"]) == {"backup"}
    assert "RESTIC_REPOSITORY" in cycle["failures"]["backup"]
    # Việc chính vẫn xong.
    assert cycle["auto"]["action"] == "run"
    assert [error["step"] for error in payload["errors"]] == ["backup"]


def test_the_loop_sends_the_open_alerts_once_through_the_enabled_channel(
    temp_config: Path,
    source: ScriptedSource,
    workdir: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Nguồn chưa có file nào nên có cảnh báo `data_stale`. Hàm gửi được thay, không gọi mạng.
    sent: list[Message] = []
    monkeypatch.setattr(TelegramNotifier, "send", lambda self, message: sent.append(message))
    token = "123456789:AAFakeTokenOnlyForTests-000000000000"
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", token)
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "-1009876543210")
    override = yaml.safe_load(temp_config.read_text(encoding="utf-8"))
    override["alerting"] = {"push": {"enabled": True, "telegram": {"enabled": True}}}
    temp_config.write_text(yaml.safe_dump(override), encoding="utf-8")

    _, first = sa_json(temp_config, "run", "loop", "--once")
    _, second = sa_json(temp_config, "run", "loop", "--once")
    clear_secret_values()

    [message] = sent
    assert "Dữ liệu cũ" in message.body
    assert "telegram: sent" in cycle_of(first)["notify"]["summary"]
    assert "telegram: idle" in cycle_of(second)["notify"]["summary"]
    logs = (workdir / "logs" / "stock_analysis.jsonl").read_text(encoding="utf-8")
    assert token not in logs + json.dumps([first, second])


def test_a_blocked_symbol_is_settled_so_the_loop_does_not_rerun_the_session(
    temp_config: Path,
    source: ScriptedSource,
    workdir: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Cổng chặn VCB (FR-024): lần chạy đầu ghi dòng `analyze` là `blocked`; chu kỳ sau coi mã đó
    # là đã xong, không tải lại hay phân tích lại cả ngày, và không sinh `pipeline_failed`.
    monkeypatch.setattr(
        _Analysis,
        "gate",
        lambda self, symbol: ("lý do chặn của test",) if symbol == "VCB" else (),
    )
    source.publish(FRIDAY)
    first_code, first = sa_json(temp_config, "run", "loop", "--once")
    fetches_after_first = len(source.fetches)

    second_code, second = sa_json(temp_config, "run", "loop", "--once")

    repository = SqliteRepository(workdir / "db" / "stock_analysis.sqlite")
    try:
        blocked = repository.list_runs(step="analyze", symbol="VCB", status="blocked")
        alerts = repository.list_alerts(include_resolved=True)
    finally:
        repository.close()
    # Một mã bị chặn là việc cần người xem (giống mã bị bỏ qua) nên chu kỳ đầu là `partial`.
    assert (first_code, first["status"]) == (1, "partial")
    assert len(blocked) == 1
    assert cycle_of(first)["auto"]["action"] == "run"
    assert cycle_of(second)["auto"]["action"] == "exit"
    assert second_code == 0
    assert len(source.fetches) == fetches_after_first
    assert "pipeline_failed" not in [alert.kind for alert in alerts]


def test_a_session_missed_after_the_first_cycle_is_seen_by_health_and_alerts(
    temp_config: Path, source: ScriptedSource, clock: FakeClock
) -> None:
    # Chu kỳ đầu vào tối thứ Sáu xong phiên 28/06; sau đó không còn chu kỳ nào, nên thứ Hai
    # 01/07 bị lỡ khi đã sang thứ Ba.
    source.publish(FRIDAY)
    assert sa(temp_config, "run", "loop", "--once").exit_code == 0
    clock.set(at(date(2024, 7, 2), 10))

    health_code, health = sa_json(temp_config, "health")
    alerts_code, _ = sa_json(temp_config, "alerts", "check")
    _, listed = sa_json(temp_config, "alerts", "list")

    sessions = [item for item in health["items"] if item["kind"] == "session"]
    assert health_code == 1
    assert [(s["session"], s["missed"]) for s in sessions] == [
        ("2024-06-28", False),
        ("2024-07-01", True),
    ]
    assert alerts_code == 0
    assert "pipeline_missed" in [alert["kind"] for alert in listed["items"]]
