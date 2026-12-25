"""Kiểm tra cấu hình máy chủ trước khi cài. Chỉ đọc, không ghi gì lên máy chủ.

`collect_facts` hỏi máy chủ bằng các lệnh chỉ-đọc; `evaluate` là hàm thuần so kết quả với yêu cầu
tối thiểu trong `deploy/requirements.yaml` và nêu mục thiếu cùng số liệu, ví dụ
“thiếu RAM: có 1,9 GiB, cần 3,5 GiB”.
"""

import re
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

import yaml

from stock_analysis.core.errors import ConfigError
from stock_analysis.ops.deploy.remote import CommandOutput, Remote, privilege_prefix

KIB_PER_GIB = 1024 * 1024
# Thư mục cài đặt nằm trên ổ nào thì đo ổ đó.
DISK_PATH = "/opt"
_KNOWN_KEYS = {
    "min_cpus",
    "min_ram_gib",
    "ram_tolerance_gib",
    "min_free_disk_gib",
    "supported_os",
    "ports_free",
    "timezone",
}
# Nhãn Docker Compose gắn cho container chạy từ thư mục cài của hệ thống.
OWN_CONTAINERS = "com.docker.compose.project.working_dir=/opt/stock-analysis/release"
_PUBLISHED_PORT = re.compile(r":(\d+)->")
_DOCKER_VERSION = re.compile(r"Docker version ([^\s,]+)")

CheckStatus = Literal["ok", "fail", "warn"]


@dataclass(frozen=True)
class SupportedOs:
    """Một hệ điều hành được hỗ trợ: `ID`, `VERSION_ID` của `/etc/os-release` và tên đọc được."""

    id: str
    version_id: str
    name: str


@dataclass(frozen=True)
class Requirements:
    """Yêu cầu tối thiểu của máy chủ, đọc từ `deploy/requirements.yaml`."""

    min_cpus: int
    min_ram_gib: float
    ram_tolerance_gib: float
    min_free_disk_gib: float
    supported_os: tuple[SupportedOs, ...]
    ports_free: tuple[int, ...]
    timezone: str

    @property
    def needed_ram_gib(self) -> float:
        return self.min_ram_gib - self.ram_tolerance_gib


def load_requirements(path: Path) -> Requirements:
    """Đọc file yêu cầu. Khóa lạ hoặc thiếu khóa là lỗi cấu hình."""
    loaded = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(loaded, dict):
        raise ConfigError(f"{path.name} phải là một bảng khóa-giá trị")
    unknown = sorted(set(loaded) - _KNOWN_KEYS)
    if unknown:
        raise ConfigError(f"{path.name} có khóa lạ: {', '.join(unknown)}")
    missing = sorted(_KNOWN_KEYS - set(loaded)) if not unknown else []
    if missing:
        raise ConfigError(f"{path.name} thiếu khóa: {', '.join(missing)}")
    return Requirements(
        min_cpus=int(loaded["min_cpus"]),
        min_ram_gib=float(loaded["min_ram_gib"]),
        ram_tolerance_gib=float(loaded["ram_tolerance_gib"]),
        min_free_disk_gib=float(loaded["min_free_disk_gib"]),
        supported_os=tuple(
            SupportedOs(
                id=str(item["id"]), version_id=str(item["version_id"]), name=str(item["name"])
            )
            for item in loaded["supported_os"]
        ),
        ports_free=tuple(int(port) for port in loaded["ports_free"]),
        timezone=str(loaded["timezone"]),
    )


@dataclass(frozen=True)
class ServerFacts:
    """Những gì đọc được từ máy chủ. Mục nào không đọc được thì `None` và có lý do ở `problems`."""

    os_id: str | None = None
    os_version_id: str | None = None
    os_name: str | None = None
    cpus: int | None = None
    ram_gib: float | None = None
    disk_total_gib: float | None = None
    disk_free_gib: float | None = None
    docker_version: str | None = None
    compose_version: str | None = None
    listening_ports: frozenset[int] = frozenset()
    ports_known: bool = False
    timezone: str | None = None
    problems: Mapping[str, str] | None = None


@dataclass(frozen=True)
class Check:
    """Kết quả một mục kiểm tra. `installable`: `--install-docker` sửa được mục này."""

    name: str
    status: CheckStatus
    detail: str
    installable: bool = False

    @property
    def ok(self) -> bool:
        return self.status != "fail"


@dataclass(frozen=True)
class PreflightReport:
    """Những gì đọc được từ máy chủ và kết quả từng mục kiểm tra."""

    facts: ServerFacts
    checks: tuple[Check, ...]

    @property
    def failures(self) -> tuple[Check, ...]:
        return tuple(check for check in self.checks if check.status == "fail")

    @property
    def warnings(self) -> tuple[Check, ...]:
        return tuple(check for check in self.checks if check.status == "warn")

    @property
    def ok(self) -> bool:
        return not self.failures


def gib(value: float) -> str:
    """Số GiB với một chữ số thập phân, dấu phẩy kiểu Việt Nam: `1,9`."""
    return f"{value:.1f}".replace(".", ",")


# --- đọc máy chủ -------------------------------------------------------------------------------


def _unix_value(text: str, key: str) -> str | None:
    for line in text.splitlines():
        name, _, value = line.partition("=")
        if name.strip() == key:
            return value.strip().strip('"')
    return None


def _why(done: CommandOutput) -> str:
    lines = (done.stderr or done.stdout).strip().splitlines()
    return lines[-1] if lines else f"mã thoát {done.exit_code}"


def collect_facts(remote: Remote) -> ServerFacts:
    """Chạy các lệnh chỉ-đọc và gom kết quả."""
    problems: dict[str, str] = {}
    values: dict[str, Any] = {}

    done = remote.run("cat /etc/os-release")
    if done.ok:
        values["os_id"] = _unix_value(done.stdout, "ID")
        values["os_version_id"] = _unix_value(done.stdout, "VERSION_ID")
        values["os_name"] = _unix_value(done.stdout, "PRETTY_NAME")
    else:
        problems["os"] = _why(done)

    done = remote.run("nproc")
    if done.ok and done.stdout.strip().isdigit():
        values["cpus"] = int(done.stdout.strip())
    else:
        problems["cpu"] = _why(done)

    done = remote.run("grep MemTotal /proc/meminfo")
    match = re.search(r"MemTotal:\s+(\d+)\s*kB", done.stdout)
    if done.ok and match:
        values["ram_gib"] = int(match.group(1)) / KIB_PER_GIB
    else:
        problems["ram"] = _why(done)

    done = remote.run(f"df -Pk {DISK_PATH}")
    rows = done.stdout.strip().splitlines()[1:]
    columns = rows[0].split() if rows else []
    if done.ok and len(columns) >= 4 and columns[1].isdigit() and columns[3].isdigit():
        values["disk_total_gib"] = int(columns[1]) / KIB_PER_GIB
        values["disk_free_gib"] = int(columns[3]) / KIB_PER_GIB
    else:
        problems["disk"] = _why(done)

    done = remote.run("docker --version")
    found = _DOCKER_VERSION.search(done.stdout)
    if done.ok and found:
        values["docker_version"] = found.group(1)
    done = remote.run("docker compose version")
    if done.ok and done.stdout.strip():
        values["compose_version"] = done.stdout.strip().split()[-1].removeprefix("v")

    done = remote.run("ss -ltnH")
    if done.ok:
        # Cài lại: cổng do chính hệ thống này đang mở không phải là bị chiếm.
        values["listening_ports"] = frozenset(_listening_ports(done.stdout) - _own_ports(remote))
        values["ports_known"] = True
    else:
        problems["ports"] = _why(done)

    done = remote.run("timedatectl show -p Timezone --value")
    if done.ok and done.stdout.strip():
        values["timezone"] = done.stdout.strip()

    return ServerFacts(**values, problems=problems)


def _own_ports(remote: Remote) -> set[int]:
    """Cổng mà các container của lần cài trước đang mở; rỗng khi chưa cài hoặc không hỏi được."""
    done = remote.run(
        f"{privilege_prefix(remote)}docker ps --filter label={OWN_CONTAINERS} "
        "--format '{{.Ports}}'"
    )
    return {int(port) for port in _PUBLISHED_PORT.findall(done.stdout)} if done.ok else set()


def _listening_ports(text: str) -> set[int]:
    """Cổng đang nghe, từ kết quả `ss -ltn` (cột địa chỉ cục bộ là cột thứ tư)."""
    ports: set[int] = set()
    for line in text.splitlines():
        columns = line.split()
        if len(columns) >= 4 and columns[0] == "LISTEN":
            local = columns[3]
            tail = local.rpartition(":")[2]
            if tail.isdigit():
                ports.add(int(tail))
    return ports


# --- đánh giá ----------------------------------------------------------------------------------


def _unreadable(name: str, label: str, facts: ServerFacts) -> Check:
    reason = (facts.problems or {}).get(name, "không rõ lý do")
    return Check(name, "fail", f"không đọc được {label}: {reason}")


def evaluate(facts: ServerFacts, requirements: Requirements) -> tuple[Check, ...]:
    """So kết quả đọc được với yêu cầu. Hàm thuần: cùng đầu vào, cùng kết quả."""
    checks = [
        _check_os(facts, requirements),
        _check_cpu(facts, requirements),
        _check_ram(facts, requirements),
        _check_disk(facts, requirements),
        _check_docker(facts),
        _check_compose(facts),
        _check_ports(facts, requirements),
        _check_timezone(facts, requirements),
    ]
    return tuple(checks)


def _check_os(facts: ServerFacts, requirements: Requirements) -> Check:
    if facts.os_id is None or facts.os_version_id is None:
        return _unreadable("os", "hệ điều hành", facts)
    wanted = ", ".join(item.name for item in requirements.supported_os)
    for item in requirements.supported_os:
        if (facts.os_id, facts.os_version_id) == (item.id, item.version_id):
            return Check("os", "ok", f"hệ điều hành: {facts.os_name or item.name}")
    return Check(
        "os",
        "fail",
        f"sai hệ điều hành: có {facts.os_name or facts.os_id}, chỉ hỗ trợ {wanted}",
    )


def _check_cpu(facts: ServerFacts, requirements: Requirements) -> Check:
    if facts.cpus is None:
        return _unreadable("cpu", "số CPU", facts)
    if facts.cpus < requirements.min_cpus:
        return Check(
            "cpu",
            "fail",
            f"thiếu CPU: có {facts.cpus} vCPU, cần {requirements.min_cpus} vCPU",
        )
    return Check("cpu", "ok", f"CPU: {facts.cpus} vCPU")


def _check_ram(facts: ServerFacts, requirements: Requirements) -> Check:
    if facts.ram_gib is None:
        return _unreadable("ram", "RAM", facts)
    needed = requirements.needed_ram_gib
    if facts.ram_gib < needed:
        return Check(
            "ram", "fail", f"thiếu RAM: có {gib(facts.ram_gib)} GiB, cần {gib(needed)} GiB"
        )
    return Check("ram", "ok", f"RAM: {gib(facts.ram_gib)} GiB")


def _check_disk(facts: ServerFacts, requirements: Requirements) -> Check:
    if facts.disk_free_gib is None:
        return _unreadable("disk", "đĩa", facts)
    if facts.disk_free_gib < requirements.min_free_disk_gib:
        return Check(
            "disk",
            "fail",
            f"thiếu đĩa: còn trống {gib(facts.disk_free_gib)} GiB, "
            f"cần {gib(requirements.min_free_disk_gib)} GiB",
        )
    return Check("disk", "ok", f"đĩa: còn trống {gib(facts.disk_free_gib)} GiB")


def _check_docker(facts: ServerFacts) -> Check:
    if facts.docker_version is None:
        return Check("docker", "fail", "thiếu Docker", installable=True)
    return Check("docker", "ok", f"Docker {facts.docker_version}")


def _check_compose(facts: ServerFacts) -> Check:
    if facts.compose_version is None:
        return Check("compose", "fail", "thiếu docker compose", installable=True)
    return Check("compose", "ok", f"docker compose {facts.compose_version}")


def _check_ports(facts: ServerFacts, requirements: Requirements) -> Check:
    if not requirements.ports_free:
        return Check("ports", "ok", "không yêu cầu cổng nào còn trống")
    if not facts.ports_known:
        return _unreadable("ports", "cổng đang nghe", facts)
    busy = sorted(set(requirements.ports_free) & facts.listening_ports)
    if busy:
        return Check("ports", "fail", f"cổng đang bị chiếm: {', '.join(map(str, busy))}")
    wanted = ", ".join(map(str, requirements.ports_free))
    return Check("ports", "ok", f"cổng {wanted} còn trống")


def _check_timezone(facts: ServerFacts, requirements: Requirements) -> Check:
    if facts.timezone is None:
        return Check("timezone", "warn", "không đọc được múi giờ của máy chủ")
    if facts.timezone != requirements.timezone:
        return Check(
            "timezone",
            "warn",
            f"múi giờ lệch: máy chủ đặt {facts.timezone}, cấu hình dùng {requirements.timezone} "
            "(container tự đặt múi giờ riêng nên không ảnh hưởng giờ chạy)",
        )
    return Check("timezone", "ok", f"múi giờ: {facts.timezone}")


def run_preflight(remote: Remote, requirements: Requirements) -> PreflightReport:
    """Đọc máy chủ rồi đánh giá. Không ghi gì."""
    facts = collect_facts(remote)
    return PreflightReport(facts=facts, checks=evaluate(facts, requirements))
