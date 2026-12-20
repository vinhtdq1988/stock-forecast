"""Bộ lập lịch: cài, xem, gỡ tác vụ của hệ điều hành (qua lệnh hệ thống giả)."""

import subprocess
import xml.etree.ElementTree as ET
from collections.abc import Sequence
from pathlib import Path

import pytest

from stock_analysis.adapters.scheduler.windows_task import WindowsTaskScheduler
from stock_analysis.core.errors import ConfigError, StockAnalysisError
from stock_analysis.core.ports import JobScheduler, JobSpec

NAMESPACE = {"t": "http://schemas.microsoft.com/windows/2004/02/mit/task"}


class FakeSystem:
    """Thay `schtasks.exe`: nhớ lệnh đã gọi và nội dung file XML tại lúc gọi."""

    def __init__(self) -> None:
        self.calls: list[list[str]] = []
        self.task_xml: str | None = None

    def __call__(self, arguments: Sequence[str]) -> subprocess.CompletedProcess[str]:
        self.calls.append(list(arguments))
        command = arguments[0]
        if command == "/Create":
            path = Path(arguments[arguments.index("/XML") + 1])
            self.task_xml = path.read_bytes().decode("utf-16")
            return _done(0)
        if command == "/Delete":
            found = self.task_xml is not None
            self.task_xml = None
            return _done(0 if found else 1, "" if found else "ERROR: không tìm thấy tác vụ")
        if command == "/Query":
            if self.task_xml is None:
                return _done(1, "ERROR: không tìm thấy tác vụ")
            return _done(0, self.task_xml)
        raise AssertionError(f"lệnh lạ: {arguments}")


def _done(code: int, text: str = "") -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess([], code, stdout=text if code == 0 else "", stderr=text)


@pytest.fixture
def project(tmp_path: Path) -> Path:
    """Thư mục dự án có dấu cách, có `config/default.yaml`."""
    root = tmp_path / "my project"
    (root / "config").mkdir(parents=True)
    (root / "config" / "default.yaml").write_text("{}\n", encoding="utf-8")
    return root


def spec(root: Path, *, wake: bool = False, minutes: int = 30) -> JobSpec:
    return JobSpec(
        program=root / "venv dir" / "Scripts" / "sa.exe",
        arguments=("run", "auto"),
        working_dir=root,
        interval_minutes=minutes,
        wake_to_run=wake,
    )


def parse(system: FakeSystem) -> ET.Element:
    assert system.task_xml is not None
    return ET.fromstring(system.task_xml.split("?>", 1)[1])


def test_the_scheduler_follows_the_port() -> None:
    scheduler: JobScheduler = WindowsTaskScheduler("Test", run=FakeSystem())

    assert scheduler is not None


def test_install_status_and_remove(project: Path) -> None:
    system = FakeSystem()
    scheduler = WindowsTaskScheduler("StockAnalysisAuto", run=system)

    assert not scheduler.status().installed
    scheduler.install(spec(project))
    status = scheduler.status()
    removed = scheduler.remove()

    assert status.installed
    assert "run auto" in status.description
    assert removed is True
    assert not scheduler.status().installed
    assert scheduler.remove() is False
    create = system.calls[1]
    assert create[:3] == ["/Create", "/TN", "StockAnalysisAuto"]
    assert "/F" in create


def test_the_task_runs_every_interval_on_every_day_and_at_logon(project: Path) -> None:
    system = FakeSystem()

    WindowsTaskScheduler("T", run=system).install(spec(project, minutes=45))

    root = parse(system)
    triggers = root.find("t:Triggers", NAMESPACE)
    assert triggers is not None
    calendar = triggers.find("t:CalendarTrigger", NAMESPACE)
    assert calendar is not None
    assert calendar.findtext("t:Repetition/t:Interval", namespaces=NAMESPACE) == "PT45M"
    assert calendar.findtext("t:Repetition/t:Duration", namespaces=NAMESPACE) == "P1D"
    # Mỗi ngày, không giới hạn thứ trong tuần, nên cuối tuần cũng chạy.
    assert calendar.find("t:ScheduleByDay/t:DaysInterval", NAMESPACE) is not None
    assert calendar.find("t:ScheduleByWeek", NAMESPACE) is None
    assert triggers.find("t:LogonTrigger", NAMESPACE) is not None


@pytest.mark.parametrize("wake", [False, True])
def test_waking_the_machine_follows_the_configuration(project: Path, wake: bool) -> None:
    system = FakeSystem()

    WindowsTaskScheduler("T", run=system).install(spec(project, wake=wake))

    settings = parse(system).find("t:Settings", NAMESPACE)
    assert settings is not None
    assert settings.findtext("t:WakeToRun", namespaces=NAMESPACE) == str(wake).lower()
    # Máy tắt vào giờ chạy thì chạy bù khi bật lại; hai lần chạy không chồng nhau.
    assert settings.findtext("t:StartWhenAvailable", namespaces=NAMESPACE) == "true"
    assert settings.findtext("t:MultipleInstancesPolicy", namespaces=NAMESPACE) == "IgnoreNew"


def test_the_task_starts_in_the_project_with_an_absolute_program_path(project: Path) -> None:
    system = FakeSystem()
    job = spec(project)

    WindowsTaskScheduler("T", run=system).install(job)

    action = parse(system).find("t:Actions/t:Exec", NAMESPACE)
    assert action is not None
    assert action.findtext("t:Command", namespaces=NAMESPACE) == str(job.program)
    assert " " in str(job.program)
    assert action.findtext("t:Arguments", namespaces=NAMESPACE) == "run auto"
    assert action.findtext("t:WorkingDirectory", namespaces=NAMESPACE) == str(project)


def test_install_replaces_the_existing_task(project: Path) -> None:
    system = FakeSystem()
    scheduler = WindowsTaskScheduler("T", run=system)

    scheduler.install(spec(project))
    scheduler.install(spec(project, minutes=10))

    assert "PT10M" in (system.task_xml or "")


def test_a_directory_without_the_default_configuration_is_refused(tmp_path: Path) -> None:
    system = FakeSystem()

    with pytest.raises(ConfigError, match=r"config.default\.yaml"):
        WindowsTaskScheduler("T", run=system).install(spec(tmp_path))

    assert system.calls == []


def test_a_relative_program_path_is_refused(project: Path) -> None:
    job = spec(project)
    relative = JobSpec(
        program=Path("sa.exe"),
        arguments=job.arguments,
        working_dir=project,
        interval_minutes=30,
        wake_to_run=False,
    )

    with pytest.raises(ConfigError, match="tuyệt đối"):
        WindowsTaskScheduler("T", run=FakeSystem()).install(relative)


def test_a_failing_system_command_is_reported(project: Path) -> None:
    def broken(arguments: Sequence[str]) -> subprocess.CompletedProcess[str]:
        return _done(1, "ERROR: Access is denied")

    with pytest.raises(StockAnalysisError, match="Access is denied"):
        WindowsTaskScheduler("T", run=broken).install(spec(project))
