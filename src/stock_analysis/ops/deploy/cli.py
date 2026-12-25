"""Dòng lệnh của `scripts/deploy.py`.

    STOCK_IP=... STOCK_USER=... STOCK_PASS=... python scripts/deploy.py [tùy chọn]

Thông tin đăng nhập chỉ đọc từ biến môi trường. Mọi dòng in ra đều qua bộ che bí mật và chỉ gọi
nơi đích là “máy chủ”. Mã thoát: 0 xong, 1 lỗi khi làm việc với máy chủ, 2 tham số hoặc cấu hình
sai.
"""

import argparse
import os
import re
import subprocess
import sys
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import TextIO

from stock_analysis.core.errors import ConfigError, StockAnalysisError
from stock_analysis.logging_setup import mask, register_secret_value
from stock_analysis.ops.deploy.flow import (
    DeployOptions,
    DeployReport,
    PreflightError,
    Release,
    deploy,
)
from stock_analysis.ops.deploy.harden import harden
from stock_analysis.ops.deploy.paramiko_remote import ParamikoRemote
from stock_analysis.ops.deploy.preflight import (
    PreflightReport,
    ServerFacts,
    collect_facts,
    gib,
    load_requirements,
)
from stock_analysis.ops.deploy.remote import SERVER, DeployError, Remote
from stock_analysis.ops.deploy.server_env import PUBLIC_VARIABLES
from stock_analysis.ops.deploy.settings import DeploySettings, read_settings

CONFIRM_WORD = "GIA CO"
INFO_BEGIN = "<!-- vps-info:begin -->"
INFO_END = "<!-- vps-info:end -->"
DEFAULT_PUBLIC_KEY = Path("~/.ssh/id_ed25519.pub")
_ENV_NAME = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*)=", re.MULTILINE)
_MARK = {"ok": "✓", "warn": "!", "fail": "✗"}


@dataclass(frozen=True)
class Dependencies:
    """Những thứ chạm ra ngoài, tiêm vào để test không cần máy chủ, git hay bàn phím.

    `connect(settings, key_file)`: `key_file` là `None` thì đăng nhập bằng mật khẩu, nếu không thì
    chỉ bằng khóa riêng ở đường dẫn đó.
    """

    connect: Callable[[DeploySettings, str | None], Remote]
    make_release: Callable[[], Release]
    ask: Callable[[str], str]
    repo_root: Path
    docs_path: Path


# --- đầu ra ------------------------------------------------------------------------------------


def _say(text: str, stream: TextIO) -> None:
    """In một dòng đã che bí mật."""
    print(mask(text), file=stream, flush=True)


def _out(text: str) -> None:
    _say(text, sys.stdout)


def _err(text: str) -> None:
    _say(text, sys.stderr)


def _print_checks(report: PreflightReport) -> None:
    for check in report.checks:
        _out(f"  {_MARK[check.status]} {check.detail}")


# --- thông tin VPS -----------------------------------------------------------------------------


def render_info(facts: ServerFacts) -> str:
    """Khối “Thông tin VPS”. Chỉ có phần cứng và phần mềm, **không** có địa chỉ hay người dùng."""
    rows = [
        ("Hệ điều hành", facts.os_name or "không rõ"),
        ("CPU", f"{facts.cpus} vCPU" if facts.cpus is not None else "không rõ"),
        ("RAM", f"{gib(facts.ram_gib)} GiB" if facts.ram_gib is not None else "không rõ"),
        (
            "Đĩa (tổng)",
            f"{gib(facts.disk_total_gib)} GiB" if facts.disk_total_gib is not None else "không rõ",
        ),
        ("Docker", facts.docker_version or "chưa cài"),
    ]
    table = "\n".join(f"| {name} | {value} |" for name, value in rows)
    return f"{INFO_BEGIN}\n| Mục | Giá trị |\n|---|---|\n{table}\n{INFO_END}"


def record_info(path: Path, facts: ServerFacts) -> None:
    """Thay khối giữa hai dấu mốc trong `docs/operations.md`; chưa có dấu mốc thì thêm một mục."""
    block = mask(render_info(facts))
    text = path.read_text(encoding="utf-8") if path.is_file() else ""
    begin, end = text.find(INFO_BEGIN), text.find(INFO_END)
    if begin >= 0 and end > begin:
        text = text[:begin] + block + text[end + len(INFO_END) :]
    else:
        text = text.rstrip("\n") + f"\n\n## Thông tin VPS\n\n{block}\n"
    path.write_text(text, encoding="utf-8")


# --- đọc đầu vào -------------------------------------------------------------------------------


def read_env_names(example: Path) -> list[str]:
    """Tên các biến được phép ghi vào `.env` của máy chủ, lấy từ `deploy/server.env.example`."""
    return _ENV_NAME.findall(example.read_text(encoding="utf-8"))


def collect_env_values(names: Sequence[str], environ: Mapping[str, str]) -> dict[str, str]:
    """Giá trị của các biến có đặt ở máy này; bí mật được đăng ký với bộ che."""
    values = {name: environ[name] for name in names if environ.get(name)}
    for name, value in values.items():
        if name not in PUBLIC_VARIABLES:
            register_secret_value(value)
    return values


def _public_key(argument: str | None, *, needed: bool) -> tuple[Path, str]:
    path = Path(argument).expanduser() if argument else DEFAULT_PUBLIC_KEY.expanduser()
    if not needed:
        return path, ""
    if not path.is_file():
        raise ConfigError(
            f"Không tìm thấy khóa công khai SSH. Chỉ đường dẫn bằng --public-key "
            f"(mặc định {DEFAULT_PUBLIC_KEY.as_posix()}); tạo khóa bằng `ssh-keygen -t ed25519`"
        )
    return path, path.read_text(encoding="utf-8").strip()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="deploy.py",
        description=(
            f"Cài hệ thống lên {SERVER}. Đặt STOCK_IP, STOCK_USER, STOCK_PASS ở biến môi trường."
        ),
    )
    parser.add_argument(
        "--install-docker", action="store_true", help="cài Docker nếu máy chủ chưa có"
    )
    parser.add_argument(
        "--harden",
        action="store_true",
        help="sau khi cài: chỉ cho đăng nhập bằng khóa SSH, tường lửa, fail2ban",
    )
    parser.add_argument(
        "--confirm-harden",
        action="store_true",
        help="xác nhận --harden mà không hỏi (dùng khi chạy không có người)",
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="chỉ kiểm tra cấu hình máy chủ, không cài gì"
    )
    parser.add_argument(
        "--record-info",
        action="store_true",
        help="ghi phần cứng và phiên bản Docker vào mục “Thông tin VPS” của docs/operations.md",
    )
    parser.add_argument(
        "--public-key",
        help=f"khóa công khai SSH cho --harden (mặc định {DEFAULT_PUBLIC_KEY.as_posix()})",
    )
    return parser


# --- chạy --------------------------------------------------------------------------------------


def _run_deploy(
    args: argparse.Namespace, remote: Remote, deps: Dependencies, env_values: Mapping[str, str]
) -> DeployReport:
    requirements = load_requirements(deps.repo_root / "deploy" / "requirements.yaml")
    options = DeployOptions(install_docker=args.install_docker, dry_run=args.dry_run)
    release = Release(commit="0" * 40, archive=b"") if args.dry_run else deps.make_release()
    try:
        report = deploy(
            remote,
            requirements=requirements,
            release=release,
            env_values=env_values,
            options=options,
        )
    except PreflightError as failed:
        _out(f"Kiểm tra cấu hình {SERVER}:")
        _print_checks(failed.report)
        raise
    _out(f"Kiểm tra cấu hình {SERVER}:")
    _print_checks(report.preflight)
    if report.installed_docker:
        _out(f"Đã cài Docker trên {SERVER}.")
    _out(
        "Chỉ kiểm tra, chưa cài gì (--dry-run)." if args.dry_run else f"Đã cài xong trên {SERVER}."
    )
    return report


def _run_harden(
    args: argparse.Namespace,
    remote: Remote,
    deps: Dependencies,
    settings: DeploySettings,
    public_key: tuple[Path, str],
) -> None:
    confirmed = args.confirm_harden
    if not confirmed:
        answer = deps.ask(
            f"Gia cố sẽ tắt đăng nhập bằng mật khẩu trên {SERVER}. Gõ {CONFIRM_WORD} để tiếp tục: "
        )
        confirmed = answer.strip().upper() == CONFIRM_WORD
    private_key = str(public_key[0].with_suffix(""))
    done = harden(
        remote,
        public_key=public_key[1],
        open_with_key=lambda: deps.connect(settings, private_key),
        confirmed=confirmed,
    )
    for step in done:
        _out(f"  ✓ {step}")


def _run(args: argparse.Namespace, environ: Mapping[str, str], deps: Dependencies) -> int:
    settings = read_settings(environ)
    names = read_env_names(deps.repo_root / "deploy" / "server.env.example")
    env_values = collect_env_values(names, environ)
    harden_wanted = args.harden and not args.dry_run
    public_key = _public_key(args.public_key, needed=harden_wanted)

    remote = deps.connect(settings, None)
    try:
        report = _run_deploy(args, remote, deps, env_values)
        if args.harden and args.dry_run:
            _out("Bỏ qua --harden vì đang chạy --dry-run.")
        if harden_wanted:
            _run_harden(args, remote, deps, settings, public_key)
        if args.record_info:
            record_info(deps.docs_path, collect_facts(remote))
            _out(f"Đã ghi mục “Thông tin VPS” vào {deps.docs_path.name}.")
        return 0 if report.preflight.ok else 1
    finally:
        remote.close()


def main(
    argv: Sequence[str] | None = None,
    *,
    environ: Mapping[str, str] | None = None,
    dependencies: Dependencies | None = None,
) -> int:
    """Chạy `deploy.py`. Trả mã thoát."""
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as stop:
        return stop.code if isinstance(stop.code, int) else 2
    deps = dependencies or default_dependencies()
    try:
        return _run(args, os.environ if environ is None else environ, deps)
    except ConfigError as error:
        _err(str(error))
        return 2
    except PreflightError as error:
        _err(str(error))
        return 1
    except (DeployError, StockAnalysisError) as error:
        _err(str(error))
        return 1
    except Exception as error:
        # Một lỗi không lường trước vẫn không được làm lộ giá trị đăng nhập.
        _err(f"Lỗi không lường trước khi làm việc với {SERVER}: {type(error).__name__}: {error}")
        return 1


# --- lắp ráp thật ------------------------------------------------------------------------------


def _git(root: Path, *arguments: str) -> bytes:
    done = subprocess.run(["git", *arguments], cwd=root, capture_output=True, check=False)
    if done.returncode != 0:
        raise DeployError(f"Lệnh git {arguments[0]} lỗi; hãy chạy từ thư mục dự án đã có commit")
    return done.stdout


def default_dependencies() -> Dependencies:
    """Kết nối SSH thật, `git archive` của commit hiện tại, hỏi bằng bàn phím."""
    root = Path(__file__).resolve().parents[4]

    def connect(settings: DeploySettings, key_file: str | None) -> Remote:
        def first_time(print_fingerprint: str) -> None:
            _err(
                f"Lần đầu kết nối: đã ghi khóa của {SERVER} (dấu vân tay {print_fingerprint}). "
                "Hãy so với dấu vân tay mà nhà cung cấp VPS hiển thị."
            )

        return ParamikoRemote(settings, key_filename=key_file, on_new_host=first_time)

    def make_release() -> Release:
        commit = _git(root, "rev-parse", "HEAD").decode("ascii").strip()
        if _git(root, "status", "--porcelain").strip():
            _err("Cảnh báo: có thay đổi chưa commit; bản cài chỉ gồm commit hiện tại.")
        archive = _git(root, "archive", "--format=tar.gz", "HEAD")
        return Release(commit=commit, archive=archive)

    return Dependencies(
        connect=connect,
        make_release=make_release,
        ask=input,
        repo_root=root,
        docs_path=root / "docs" / "operations.md",
    )
