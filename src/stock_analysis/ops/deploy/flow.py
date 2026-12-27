"""Trình tự cài hệ thống lên máy chủ. Không bước nào cần người vận hành can thiệp.

Cấu trúc trên máy chủ:

    /opt/stock-analysis/
        data/       dữ liệu; **không bao giờ** bị xóa hay ghi đè khi cài lại
        config/     cấu hình của máy chủ; chỉ chép thêm file còn thiếu
        .env        bí mật của kho sao lưu và dashboard (mode 600); chỉ thay biến được đặt
        release/    mã nguồn của lần cài gần nhất (thay mới mỗi lần)

Cài lại chỉ thay `release/` và dựng lại image.
"""

import re
import shlex
from collections.abc import Mapping
from dataclasses import dataclass, replace

from stock_analysis.logging_setup import register_secret_value
from stock_analysis.ops.deploy.preflight import (
    Check,
    PreflightReport,
    Requirements,
    run_preflight,
)
from stock_analysis.ops.deploy.remote import SERVER, DeployError, Remote, privilege_prefix, require
from stock_analysis.ops.deploy.server_env import (
    PROXY_SERVICE,
    PUBLIC_VARIABLES,
    WEB_SERVICE,
    ServerEnv,
    dashboard_ports,
    env_text,
    merge_env,
    parse_env,
)

ROOT_DIR = "/opt/stock-analysis"
DATA_DIR = f"{ROOT_DIR}/data"
CONFIG_DIR = f"{ROOT_DIR}/config"
RELEASE_DIR = f"{ROOT_DIR}/release"
ENV_FILE = f"{ROOT_DIR}/.env"
# Mã người dùng của tiến trình trong container (xem `Dockerfile`); thư mục `data/` phải ghi được.
APP_UID = 10001

_STAGED_ARCHIVE = "/tmp/stock-analysis-release.tar.gz"
_STAGED_ENV = "/tmp/stock-analysis-server.env"
_STAGED_DOCKER_SCRIPT = "/tmp/stock-analysis-install-docker.sh"
_COMMIT = re.compile(r"[0-9a-f]{40}")
BUILD_TIMEOUT = 60 * 60.0
# Mạng Docker dùng chung với reverse proxy của dự án khác trên máy chủ (xem `docker-compose.yml`).
EDGE_NETWORK = "edge"
DOCKER_INSTALL_TIMEOUT = 30 * 60.0

# Cài Docker từ kho apt chính thức của Docker (https://docs.docker.com/engine/install/ubuntu/).
INSTALL_DOCKER_SCRIPT = """\
set -eu
export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y ca-certificates curl
install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
chmod a+r /etc/apt/keyrings/docker.asc
. /etc/os-release
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] \
https://download.docker.com/linux/ubuntu ${VERSION_CODENAME} stable" \
> /etc/apt/sources.list.d/docker.list
apt-get update
apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
systemctl enable --now docker
"""


@dataclass(frozen=True)
class Release:
    """Mã nguồn sẽ cài: commit và bản nén `git archive` của chính commit đó."""

    commit: str
    archive: bytes

    def __post_init__(self) -> None:
        if not _COMMIT.fullmatch(self.commit):
            raise DeployError("Mã commit phải gồm 40 chữ số thập lục phân")


@dataclass(frozen=True)
class DeployOptions:
    """Tùy chọn của một lần cài: tự cài Docker nếu thiếu, hoặc chỉ kiểm tra (`dry_run`)."""

    install_docker: bool = False
    dry_run: bool = False


@dataclass(frozen=True)
class DeployReport:
    """Kết quả một lần cài: bảng kiểm tra, đã cài chưa (`dry_run` thì chưa), có cài Docker không."""

    preflight: PreflightReport
    deployed: bool
    installed_docker: bool = False


def describe(checks: tuple[Check, ...]) -> str:
    return "\n".join(f"  - {check.detail}" for check in checks)


def _blocking(report: PreflightReport, options: DeployOptions) -> tuple[Check, ...]:
    """Mục không đạt mà lần chạy này không tự sửa được."""
    return tuple(
        check for check in report.failures if not (options.install_docker and check.installable)
    )


class PreflightError(DeployError):
    """Máy chủ chưa đạt yêu cầu. `report` có đủ mọi mục kiểm tra để người gọi in ra."""

    def __init__(self, message: str, report: PreflightReport) -> None:
        super().__init__(message)
        self.report = report


def _refuse(
    report: PreflightReport, blocking: tuple[Check, ...], options: DeployOptions
) -> PreflightError:
    lines = [f"Cấu hình của {SERVER} chưa đạt, chưa cài gì:", describe(blocking)]
    if any(check.installable for check in blocking) and not options.install_docker:
        lines.append("Thêm --install-docker để cài Docker tự động.")
    return PreflightError("\n".join(lines), report)


def _install_docker(remote: Remote, prefix: str) -> None:
    remote.put(INSTALL_DOCKER_SCRIPT.encode("utf-8"), _STAGED_DOCKER_SCRIPT, mode=0o700)
    require(
        remote.run(f"{prefix}sh {_STAGED_DOCKER_SCRIPT}", timeout=DOCKER_INSTALL_TIMEOUT),
        "cài Docker",
    )
    remote.run(f"rm -f {_STAGED_DOCKER_SCRIPT}")


def _in_release(prefix: str, command: str, commit: str) -> str:
    return f"cd {RELEASE_DIR} && {prefix}env GIT_COMMIT={commit} {command}"


def _sync_code(remote: Remote, prefix: str, release: Release) -> None:
    new = f"{ROOT_DIR}/release.new"
    require(remote.run(f"{prefix}mkdir -p {DATA_DIR} {CONFIG_DIR}"), "tạo thư mục dữ liệu")
    require(
        remote.run(f"{prefix}chown {APP_UID}:{APP_UID} {DATA_DIR}"), "đặt quyền thư mục dữ liệu"
    )
    require(remote.run(f"{prefix}rm -rf {new}"), "dọn thư mục tạm")
    require(remote.run(f"{prefix}mkdir -p {new}"), "tạo thư mục mã nguồn")
    remote.put(release.archive, _STAGED_ARCHIVE, mode=0o600)
    require(remote.run(f"{prefix}tar -xzf {_STAGED_ARCHIVE} -C {new}"), "giải nén mã nguồn")
    remote.run(f"rm -f {_STAGED_ARCHIVE}")
    require(remote.run(f"{prefix}rm -rf {RELEASE_DIR}"), "thay mã nguồn cũ")
    require(remote.run(f"{prefix}mv {new} {RELEASE_DIR}"), "đặt mã nguồn mới")


def _seed_config(remote: Remote, prefix: str) -> None:
    """Chép file cấu hình của bản cài vào `config/` **chỉ khi file đó chưa có**."""
    script = (
        f'cd {RELEASE_DIR}/config && for f in *; do [ -e "{CONFIG_DIR}/$f" ] || '
        f'cp -r "$f" "{CONFIG_DIR}/$f"; done'
    )
    require(remote.run(f"{prefix}sh -c {shlex.quote(script)}"), "chép cấu hình")


def _read_env(remote: Remote, prefix: str) -> str:
    """`.env` đang có trên máy chủ, rỗng khi chưa có. Đọc lỗi thì dừng: ghi đè mà không biết nội
    dung cũ sẽ làm mất bí mật. Mọi giá trị đọc được đều được đăng ký với bộ che."""
    command = f"test ! -e {ENV_FILE} || cat {ENV_FILE}"
    text = require(
        remote.run(f"{prefix}sh -c {shlex.quote(command)}"), "đọc file .env đang có"
    ).stdout
    for name, value in parse_env(text).items():
        if name not in PUBLIC_VARIABLES:
            register_secret_value(value)
    return text


def _write_env(remote: Remote, prefix: str, existing: str, env: ServerEnv) -> None:
    if env.text != existing:
        remote.put(env.text.encode("utf-8"), _STAGED_ENV, mode=0o600)
        require(remote.run(f"{prefix}install -m 600 {_STAGED_ENV} {ENV_FILE}"), "ghi file .env")
        remote.run(f"rm -f {_STAGED_ENV}")
    else:
        # Không có gì mới: giữ .env sẵn có, hoặc tạo file rỗng để compose đọc được.
        create = f"test -e {ENV_FILE} || (umask 077 && : > {ENV_FILE})"
        require(remote.run(f"{prefix}sh -c {shlex.quote(create)}"), "tạo file .env")
    require(remote.run(f"{prefix}chmod 600 {ENV_FILE}"), "đặt quyền file .env")
    require(remote.run(f"{prefix}ln -sfn {ENV_FILE} {RELEASE_DIR}/.env"), "nối file .env")


def _ensure_edge_network(remote: Remote, prefix: str) -> None:
    """Tạo mạng dùng chung khi chưa có. Có rồi thì giữ nguyên vì dự án khác đang dùng."""
    if not remote.run(f"{prefix}docker network inspect {EDGE_NETWORK}").ok:
        require(
            remote.run(f"{prefix}docker network create {EDGE_NETWORK}"),
            "tạo mạng Docker dùng chung",
        )


def _start(remote: Remote, prefix: str, commit: str, dashboard: tuple[str, ...]) -> None:
    require(
        remote.run(_in_release(prefix, "docker compose build", commit), timeout=BUILD_TIMEOUT),
        "dựng image",
    )
    if WEB_SERVICE in dashboard:
        _ensure_edge_network(remote, prefix)
    require(
        remote.run(_in_release(prefix, "docker compose up -d", commit), timeout=BUILD_TIMEOUT),
        "khởi động container",
    )
    if PROXY_SERVICE in dashboard:
        # `release/` vừa bị thay nên container cũ còn giữ Caddyfile cũ; compose không nhận ra.
        again = f"docker compose up -d --force-recreate --no-deps {PROXY_SERVICE}"
        require(remote.run(_in_release(prefix, again, commit)), "khởi động lại proxy")
    require(
        remote.run(
            _in_release(prefix, "docker compose run --rm -T app sa db migrate", commit),
            timeout=BUILD_TIMEOUT,
        ),
        "nâng cấp cơ sở dữ liệu",
    )
    done = remote.run(_in_release(prefix, "docker compose ps --status running --services", commit))
    stopped = sorted({"app", *dashboard} - set(done.stdout.split()))
    if stopped:
        names = " ".join(stopped)
        raise DeployError(
            f"Container không chạy sau khi cài: {names}. "
            f"Xem log bằng `docker compose logs {names}` trên {SERVER}"
        )


def deploy(
    remote: Remote,
    *,
    requirements: Requirements,
    release: Release,
    env_values: Mapping[str, str],
    options: DeployOptions,
) -> DeployReport:
    """Kiểm tra máy chủ rồi cài. Kiểm tra không đạt thì không ghi gì lên máy chủ."""
    env_text(env_values)  # giá trị không ghi an toàn được phải dừng trước mọi thay đổi
    prefix = privilege_prefix(remote)
    existing = _read_env(remote, prefix)
    env = merge_env(existing, env_values)
    ports = dashboard_ports({**parse_env(existing), **env_values})
    requirements = replace(requirements, ports_free=(*requirements.ports_free, *ports))
    report = run_preflight(remote, requirements)
    blocking = _blocking(report, options)
    if blocking:
        raise _refuse(report, blocking, options)
    if options.dry_run:
        return DeployReport(preflight=report, deployed=False)

    needs_docker = any(check.installable for check in report.failures)
    if needs_docker:
        _install_docker(remote, prefix)
        again = run_preflight(remote, requirements)
        if not again.ok:
            raise _refuse(again, again.failures, options)
        report = again
    _sync_code(remote, prefix, release)
    _seed_config(remote, prefix)
    _write_env(remote, prefix, existing, env)
    _start(remote, prefix, release.commit, env.services)
    return DeployReport(preflight=report, deployed=True, installed_docker=needs_docker)
