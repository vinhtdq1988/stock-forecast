"""Tác vụ của Windows Task Scheduler, tạo từ file XML qua `schtasks.exe` (R8).

XML là cách duy nhất đặt được thư mục làm việc, chạy bù khi máy bật lại và đánh thức máy.
"""

import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from collections.abc import Callable, Sequence
from pathlib import Path
from xml.sax.saxutils import escape

from stock_analysis.core.errors import ConfigError, StockAnalysisError
from stock_analysis.core.ports import JobSpec, JobStatus

TASK_NAME = "StockAnalysisAuto"
_NAMESPACE = {"t": "http://schemas.microsoft.com/windows/2004/02/mit/task"}
_DEFAULT_CONFIG = Path("config") / "default.yaml"

Runner = Callable[[Sequence[str]], "subprocess.CompletedProcess[str]"]


def run_schtasks(arguments: Sequence[str]) -> "subprocess.CompletedProcess[str]":
    """Gọi `schtasks.exe` với các đối số đã cho."""
    program = shutil.which("schtasks")
    if program is None:
        raise StockAnalysisError("Không tìm thấy schtasks.exe: bộ lập lịch này chỉ có trên Windows")
    return subprocess.run(
        [program, *arguments],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
        timeout=60,
    )


def _task_xml(spec: JobSpec) -> str:
    wake = "true" if spec.wake_to_run else "false"
    return f"""<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.4" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <RegistrationInfo>
    <Description>Chạy `sa run auto` định kỳ để phân tích sau mỗi phiên giao dịch.</Description>
  </RegistrationInfo>
  <Triggers>
    <LogonTrigger>
      <Enabled>true</Enabled>
    </LogonTrigger>
    <CalendarTrigger>
      <Repetition>
        <Interval>PT{spec.interval_minutes}M</Interval>
        <Duration>P1D</Duration>
        <StopAtDurationEnd>false</StopAtDurationEnd>
      </Repetition>
      <StartBoundary>2000-01-01T00:00:00</StartBoundary>
      <Enabled>true</Enabled>
      <ScheduleByDay>
        <DaysInterval>1</DaysInterval>
      </ScheduleByDay>
    </CalendarTrigger>
  </Triggers>
  <Principals>
    <Principal id="Author">
      <LogonType>InteractiveToken</LogonType>
      <RunLevel>LeastPrivilege</RunLevel>
    </Principal>
  </Principals>
  <Settings>
    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>
    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>
    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
    <AllowHardTerminate>true</AllowHardTerminate>
    <StartWhenAvailable>true</StartWhenAvailable>
    <RunOnlyIfNetworkAvailable>false</RunOnlyIfNetworkAvailable>
    <AllowStartOnDemand>true</AllowStartOnDemand>
    <Enabled>true</Enabled>
    <Hidden>false</Hidden>
    <WakeToRun>{wake}</WakeToRun>
    <ExecutionTimeLimit>PT1H</ExecutionTimeLimit>
    <Priority>7</Priority>
  </Settings>
  <Actions Context="Author">
    <Exec>
      <Command>{escape(str(spec.program))}</Command>
      <Arguments>{escape(subprocess.list2cmdline(spec.arguments))}</Arguments>
      <WorkingDirectory>{escape(str(spec.working_dir))}</WorkingDirectory>
    </Exec>
  </Actions>
</Task>
"""


def _describe(xml: str) -> str:
    """Việc của tác vụ đã cài, đọc từ XML mà `schtasks` trả về."""
    try:
        root = ET.fromstring(xml.split("?>", 1)[-1])
        command = root.findtext("t:Actions/t:Exec/t:Command", namespaces=_NAMESPACE)
        arguments = root.findtext("t:Actions/t:Exec/t:Arguments", namespaces=_NAMESPACE)
        folder = root.findtext("t:Actions/t:Exec/t:WorkingDirectory", namespaces=_NAMESPACE)
        interval = root.findtext(
            "t:Triggers/t:CalendarTrigger/t:Repetition/t:Interval", namespaces=_NAMESPACE
        )
        wake = root.findtext("t:Settings/t:WakeToRun", namespaces=_NAMESPACE)
    except ET.ParseError:
        return xml.strip()[:200]
    parts = [f"{command} {arguments or ''}".strip()]
    if folder:
        parts.append(f"thư mục làm việc {folder}")
    if interval:
        parts.append(f"chạy lại mỗi {interval.removeprefix('PT').removesuffix('M')} phút")
    parts.append("đánh thức máy" if wake == "true" else "không đánh thức máy")
    return "; ".join(parts)


class WindowsTaskScheduler:
    """Cài, gỡ và xem tác vụ chạy tự động bằng Windows Task Scheduler."""

    def __init__(self, name: str = TASK_NAME, *, run: Runner = run_schtasks) -> None:
        self._name = name
        self._run = run

    def install(self, spec: JobSpec) -> None:
        if not spec.program.is_absolute():
            raise ConfigError(f"Đường dẫn chương trình phải là đường dẫn tuyệt đối: {spec.program}")
        if not (spec.working_dir / _DEFAULT_CONFIG).is_file():
            raise ConfigError(
                f"Thư mục {spec.working_dir} không có {_DEFAULT_CONFIG.as_posix()}. "
                "Hãy chạy `sa schedule install` từ thư mục gốc của dự án"
            )
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "task.xml"
            # `schtasks` đọc file XML ở dạng UTF-16.
            path.write_bytes(_task_xml(spec).encode("utf-16"))
            self._check(self._run(["/Create", "/TN", self._name, "/XML", str(path), "/F"]), "cài")

    def remove(self) -> bool:
        if not self.status().installed:
            return False
        self._check(self._run(["/Delete", "/TN", self._name, "/F"]), "gỡ")
        return True

    def status(self) -> JobStatus:
        done = self._run(["/Query", "/TN", self._name, "/XML"])
        if done.returncode != 0:
            return JobStatus(installed=False)
        return JobStatus(installed=True, description=_describe(done.stdout))

    @staticmethod
    def _check(done: "subprocess.CompletedProcess[str]", action: str) -> None:
        if done.returncode != 0:
            detail = (done.stderr or done.stdout).strip() or f"mã thoát {done.returncode}"
            raise StockAnalysisError(f"Không {action} được tác vụ của Windows: {detail}")
