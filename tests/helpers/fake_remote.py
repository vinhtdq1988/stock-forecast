"""`Remote` giả: ghi lại mọi lệnh và trả kết quả theo kịch bản, không cần máy chủ hay SSH."""

from collections.abc import Callable

from stock_analysis.ops.deploy.remote import CommandOutput

GIB_KB = 1024 * 1024
OS_RELEASE_UBUNTU_2404 = (
    'PRETTY_NAME="Ubuntu 24.04.1 LTS"\nNAME="Ubuntu"\nVERSION_ID="24.04"\n'
    'VERSION="24.04.1 LTS (Noble Numbat)"\nID=ubuntu\nID_LIKE=debian\n'
)
OS_RELEASE_DEBIAN_12 = 'PRETTY_NAME="Debian GNU/Linux 12 (bookworm)"\nVERSION_ID="12"\nID=debian\n'
# Hai cổng đang nghe trên máy sạch: SSH và resolver cục bộ.
SS_FREE = (
    "LISTEN 0 128 0.0.0.0:22 0.0.0.0:*\n"
    "LISTEN 0 4096 127.0.0.53%lo:53 0.0.0.0:*\n"
    "LISTEN 0 128 [::]:22 [::]:*\n"
)
SS_PORT_80_BUSY = SS_FREE + "LISTEN 0 511 0.0.0.0:80 0.0.0.0:*\n"


class FakeRemote:
    """Mỗi quy tắc là một đoạn chuỗi của lệnh; quy tắc đăng ký trước được xét trước.

    Lệnh không khớp quy tắc nào thành công với đầu ra rỗng. `events` là thứ tự mọi việc đã làm
    (`run`, `put`, `close`), dùng để kiểm thứ tự các bước.
    """

    def __init__(self) -> None:
        self.events: list[tuple[str, str]] = []
        self.files: dict[str, tuple[bytes, int]] = {}
        self.closed = False
        self._rules: list[tuple[str, CommandOutput]] = []
        self._hooks: list[tuple[str, Callable[[], object]]] = []

    # --- kịch bản ------------------------------------------------------------------------------

    def after(self, fragment: str, then: Callable[[], object]) -> "FakeRemote":
        """Chạy `then` ngay sau lệnh đầu tiên chứa `fragment` (để mô phỏng máy chủ đổi trạng thái,
        ví dụ có Docker sau khi cài). Mỗi móc chỉ chạy một lần."""
        self._hooks.append((fragment, then))
        return self

    def when(
        self, fragment: str, *, stdout: str = "", stderr: str = "", exit_code: int = 0
    ) -> "FakeRemote":
        """Lệnh chứa `fragment` trả kết quả này (quy tắc đầu tiên khớp thắng)."""
        self._rules.append((fragment, CommandOutput("", exit_code, stdout, stderr)))
        return self

    def prepend(
        self, fragment: str, *, stdout: str = "", stderr: str = "", exit_code: int = 0
    ) -> "FakeRemote":
        """Như `when` nhưng được xét trước mọi quy tắc đã có (để ghi đè kịch bản mặc định)."""
        self._rules.insert(0, (fragment, CommandOutput("", exit_code, stdout, stderr)))
        return self

    # --- Remote --------------------------------------------------------------------------------

    def run(self, command: str, *, timeout: float | None = None) -> CommandOutput:
        self.events.append(("run", command))
        for hook in [item for item in self._hooks if item[0] in command]:
            self._hooks.remove(hook)
            hook[1]()
        for fragment, made in self._rules:
            if fragment in command:
                return CommandOutput(command, made.exit_code, made.stdout, made.stderr)
        return CommandOutput(command, 0)

    def put(self, data: bytes, path: str, *, mode: int = 0o644) -> None:
        self.events.append(("put", path))
        self.files[path] = (data, mode)

    def close(self) -> None:
        self.events.append(("close", ""))
        self.closed = True

    # --- đọc lại -------------------------------------------------------------------------------

    @property
    def commands(self) -> list[str]:
        return [value for kind, value in self.events if kind == "run"]

    def index_of(self, fragment: str) -> int:
        """Vị trí (trong `events`) của việc đầu tiên có chứa `fragment`; -1 nếu không có."""
        for index, (_, value) in enumerate(self.events):
            if fragment in value:
                return index
        return -1

    def ran(self, fragment: str) -> bool:
        return self.index_of(fragment) >= 0


def healthy_server(
    *,
    os_release: str = OS_RELEASE_UBUNTU_2404,
    cpus: int = 2,
    mem_kib: int = int(3.8 * GIB_KB),
    disk_total_kib: int = 80 * GIB_KB,
    disk_free_kib: int = 60 * GIB_KB,
    docker: bool = True,
    compose: bool = True,
    listening: str = SS_FREE,
    timezone: str = "Asia/Ho_Chi_Minh",
    root: bool = True,
    app_running: bool = True,
) -> FakeRemote:
    """Máy Ubuntu 24.04, 2 vCPU, “4 GB” (báo 3,8 GiB) với Docker: ca đạt của preflight."""
    remote = FakeRemote()
    remote.when("id -u", stdout="0\n" if root else "1000\n")
    remote.when("/etc/os-release", stdout=os_release)
    remote.when("nproc", stdout=f"{cpus}\n")
    remote.when("/proc/meminfo", stdout=f"MemTotal:       {mem_kib} kB\n")
    remote.when(
        "df -Pk",
        stdout=(
            "Filesystem     1024-blocks      Used Available Capacity Mounted on\n"
            f"/dev/vda1      {disk_total_kib} {disk_total_kib - disk_free_kib} "
            f"{disk_free_kib}  25% /\n"
        ),
    )
    if docker:
        remote.when("docker --version", stdout="Docker version 27.3.1, build ce12230\n")
    else:
        remote.when("docker --version", stderr="docker: command not found\n", exit_code=127)
    if compose:
        remote.when("docker compose version", stdout="Docker Compose version v2.29.7\n")
    else:
        remote.when(
            "docker compose version",
            stderr="docker: 'compose' is not a docker command\n",
            exit_code=1,
        )
    remote.when("ss -ltn", stdout=listening)
    remote.when("timedatectl", stdout=f"{timezone}\n")
    remote.when("--status running", stdout="app\n" if app_running else "")
    return remote
