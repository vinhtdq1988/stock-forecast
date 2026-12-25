"""Địa chỉ, người dùng và mật khẩu của máy chủ không lọt ra ngoài (FR-009, C-06).

Có hai nửa: (a) chạy cả luồng triển khai với `Remote` giả, ép mọi đường lỗi, rồi tìm ba giá trị mẫu
trong mọi thứ nhìn thấy được; (b) quét các file git theo dõi.
"""

import logging
import re
import subprocess
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest

from stock_analysis.logging_setup import clear_secret_values
from stock_analysis.ops.deploy.cli import Dependencies, main
from stock_analysis.ops.deploy.flow import Release
from stock_analysis.ops.deploy.remote import CommandOutput, DeployError, Remote
from stock_analysis.ops.deploy.settings import DeploySettings
from tests.helpers.fake_remote import GIB_KB, FakeRemote, healthy_server
from tests.helpers.pipeline_world import ROOT

# Rất lạ để không trùng với chữ thường nào.
HOST = "203.0.113.77"
USER = "tk-van-hanh-zq81"
PASSWORD = "Mk-Ssh-Zq81-Rat-La"
SECRETS = (HOST, USER, PASSWORD)
PASSWORD_HASH = "scrypt$16384$8$1$TXVvaVpxODE=$QmFtWnE4MQ=="
API_KEY_HASH = "scrypt$16384$8$1$TXVvaUtob2E=$QmFtS2hvYQ=="
SESSION_SECRET = "Khoa-Ky-Phien-Zq81-Rat-La-Du-Ba-Muoi-Hai"
OLD_SECRET = "Khoa-Nguon-Cu-Zq81-Rat-La"
# Chỉ được có trong `.env` gửi lên máy chủ, không ở nơi nào người khác nhìn thấy.
DASHBOARD_SECRETS = (PASSWORD_HASH, API_KEY_HASH, SESSION_SECRET, OLD_SECRET)
ENVIRON = {
    "STOCK_IP": HOST,
    "STOCK_USER": USER,
    "STOCK_PASS": PASSWORD,
    "RESTIC_REPOSITORY": "s3:https://kho.example/bucket",
    "RESTIC_PASSWORD": "Mk-Kho-Zq81-Rat-La",
    "DASHBOARD_USER": "nguoi-xem-zq81",
    "DASHBOARD_PASSWORD_HASH": PASSWORD_HASH,
    "API_KEY_HASH": API_KEY_HASH,
    "DASHBOARD_SESSION_SECRET": SESSION_SECRET,
}
LEAKY = f"ssh: connect to host {HOST} port 22: refused; user {USER}; password {PASSWORD}"


@pytest.fixture(autouse=True)
def clean_registry() -> Iterator[None]:
    clear_secret_values()
    yield
    clear_secret_values()


class Session:
    """Một lần chạy `main` có ghi lại mọi thứ nhìn thấy được."""

    def __init__(self, tmp_path: Path, remote: FakeRemote, *, connect_error: str | None = None):
        self.remote = remote
        self.connect_error = connect_error
        self.docs = tmp_path / "operations.md"
        self.docs.write_text("# Vận hành\n", encoding="utf-8")
        public = tmp_path / "id_test.pub"
        public.write_text("ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAItest test\n", encoding="utf-8")
        self.public = public
        self.tmp_path = tmp_path

    def connect(self, settings: DeploySettings, key_file: str | None) -> Remote:
        if self.connect_error is not None:
            raise DeployError(self.connect_error)
        return self.remote if key_file is None else healthy_server()

    def run(self, *arguments: str) -> int:
        dependencies = Dependencies(
            connect=self.connect,
            make_release=lambda: Release(commit="a" * 40, archive=b"tar"),
            ask=lambda _prompt: "GIA CO",
            repo_root=ROOT,
            docs_path=self.docs,
        )
        return main(
            [*arguments, "--public-key", str(self.public)],
            environ=ENVIRON,
            dependencies=dependencies,
        )

    def visible(self, capsys: pytest.CaptureFixture[str], caplog: pytest.LogCaptureFixture) -> str:
        """Mọi thứ người vận hành hoặc người đọc log có thể thấy, kể cả file tạo ra."""
        captured = capsys.readouterr()
        files = [
            path.read_text(encoding="utf-8", errors="replace")
            for path in self.tmp_path.rglob("*")
            if path.is_file()
        ]
        sent = [
            *self.remote.commands,
            *(data.decode("utf-8", "replace") for data, _ in self.remote.files.values()),
        ]
        return "\n".join([captured.out, captured.err, caplog.text, *files, *sent])


def assert_no_secret(text: str) -> None:
    for secret in SECRETS:
        assert secret not in text, "lộ một giá trị đăng nhập"


Scenario = Callable[[Path], Session]


def clean_deploy(tmp_path: Path) -> Session:
    return Session(tmp_path, healthy_server())


def connection_refused(tmp_path: Path) -> Session:
    return Session(tmp_path, healthy_server(), connect_error=LEAKY)


def preflight_fails(tmp_path: Path) -> Session:
    return Session(tmp_path, healthy_server(mem_kib=GIB_KB))


def command_fails_and_echoes_secrets(tmp_path: Path) -> Session:
    remote = healthy_server()
    remote.prepend("docker compose build", stderr=f"pull access denied\n{LEAKY}\n", exit_code=1)
    return Session(tmp_path, remote)


def command_output_contains_secrets_on_success(tmp_path: Path) -> Session:
    remote = healthy_server()
    remote.prepend("docker compose up -d", stdout=LEAKY, stderr=LEAKY)
    remote.prepend("sa db migrate", exit_code=1, stdout=LEAKY, stderr="")
    return Session(tmp_path, remote)


def os_release_contains_secrets(tmp_path: Path) -> Session:
    remote = healthy_server(os_release=f'PRETTY_NAME="{LEAKY}"\nVERSION_ID="1"\nID=x\n')
    return Session(tmp_path, remote)


SCENARIOS: list[Scenario] = [
    clean_deploy,
    connection_refused,
    preflight_fails,
    command_fails_and_echoes_secrets,
    command_output_contains_secrets_on_success,
    os_release_contains_secrets,
]


@pytest.mark.parametrize("scenario", SCENARIOS, ids=lambda scenario: scenario.__name__)
@pytest.mark.parametrize("arguments", [(), ("--dry-run", "--record-info")], ids=["deploy", "dry"])
def test_no_secret_value_is_visible_anywhere(
    scenario: Scenario,
    arguments: tuple[str, ...],
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.DEBUG)
    session = scenario(tmp_path)

    session.run(*arguments)

    assert_no_secret(session.visible(capsys, caplog))


@pytest.mark.parametrize("failing", ["sshd -t", "ufw --force enable", "reload ssh", "fail2ban"])
def test_no_secret_value_is_visible_when_hardening_fails(
    failing: str,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.DEBUG)
    remote = healthy_server()
    remote.prepend(failing, stderr=LEAKY, stdout=LEAKY, exit_code=1)
    session = Session(tmp_path, remote)

    code = session.run("--harden", "--confirm-harden")

    assert code == 1
    assert_no_secret(session.visible(capsys, caplog))


def test_the_failure_message_still_says_something_useful(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    session = command_fails_and_echoes_secrets(tmp_path)

    code = session.run()

    err = capsys.readouterr().err
    assert code == 1
    assert "máy chủ" in err
    assert "***" in err


def test_a_command_sent_to_the_server_never_carries_the_ssh_password(tmp_path: Path) -> None:
    session = clean_deploy(tmp_path)

    session.run("--harden", "--confirm-harden")

    assert PASSWORD not in "\n".join(session.remote.commands)
    assert "STOCK_PASS" not in "\n".join(session.remote.commands)


def test_raw_command_output_is_what_hides_the_secret_not_the_fake() -> None:
    """Chắc chắn kịch bản thật sự đưa giá trị vào đầu ra, nếu không các test trên vô nghĩa."""
    remote = healthy_server()
    remote.prepend("docker compose build", stderr=LEAKY, exit_code=1)

    done: CommandOutput = remote.run("docker compose build")

    assert all(secret in done.stderr for secret in SECRETS)


def test_dashboard_secrets_reach_only_the_env_file(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    remote = healthy_server()
    remote.prepend("cat /opt/stock-analysis/.env", stdout=f"SA_X__API_KEY={OLD_SECRET}\n")
    remote.prepend(
        "docker compose build", stderr=" ".join(["lỗi", *DASHBOARD_SECRETS]), exit_code=1
    )
    session = Session(tmp_path, remote)

    assert session.run() == 1

    sent = {path: data.decode("utf-8", "replace") for path, (data, _) in remote.files.items()}
    env = sent.pop("/tmp/stock-analysis-server.env")
    captured = capsys.readouterr()
    seen = "\n".join([captured.out, captured.err, caplog.text, *remote.commands, *sent.values()])
    for value in DASHBOARD_SECRETS:
        assert value in env
        assert value not in seen


def test_the_env_example_has_names_only() -> None:
    text = (ROOT / "deploy" / "server.env.example").read_text(encoding="utf-8")
    lines = [line for line in text.splitlines() if line and not line.startswith("#")]

    assert "DASHBOARD_PASSWORD_HASH=" in lines
    assert [line for line in lines if not line.endswith("=")] == []


# --- (b) quét file được git theo dõi -----------------------------------------------------------

# `STOCK_PASS=<giá trị>` hay `STOCK_IP=...` là chỗ giữ chỗ trong tài liệu; giá trị thật thì không.
ASSIGNMENT = re.compile(r"\bSTOCK_(?:PASS|IP|USER)\s*[:=]\s*(?P<value>\S+)")
PLACEHOLDER = re.compile(r"^[\"'`]?(?:<|\$|\.\.\.|…|\*\*\*|\{|%|\[)|^[\"'`]*$")
TEXT_SUFFIXES = {".py", ".md", ".yaml", ".yml", ".toml", ".txt", ".cfg", ".ini", ".json", ".sh", ""}


def tracked_files() -> list[Path]:
    done = subprocess.run(
        ["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, check=True, timeout=60
    )
    names = [name for name in done.stdout.decode("utf-8").split("\0") if name]
    return [ROOT / name for name in names]


def test_the_scan_has_files_to_look_at() -> None:
    files = tracked_files()

    assert any(path.name == "pyproject.toml" for path in files)


def test_no_tracked_file_assigns_a_real_value_to_the_server_variables() -> None:
    found = []
    for path in tracked_files():
        relative = path.relative_to(ROOT).as_posix()
        # Test dùng giá trị mẫu cố ý; chúng được chặn ở nửa (a), không phải ở đây.
        if relative.startswith("tests/") or path.suffix not in TEXT_SUFFIXES or not path.is_file():
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        for match in ASSIGNMENT.finditer(text):
            if not PLACEHOLDER.match(match.group("value")):
                found.append(f"{relative}: {match.group(0)}")

    assert found == []


@pytest.mark.parametrize(
    "line",
    ["STOCK_PASS=hunter2-xyz", "export STOCK_IP=203.0.113.9", "STOCK_USER: root-user"],
)
def test_the_scan_pattern_catches_real_assignments(line: str) -> None:
    match = ASSIGNMENT.search(line)

    assert match is not None
    assert PLACEHOLDER.match(match.group("value")) is None


@pytest.mark.parametrize("line", ["STOCK_PASS=<giá trị>", "STOCK_IP=...", "STOCK_USER=$USER"])
def test_the_scan_pattern_lets_placeholders_through(line: str) -> None:
    match = ASSIGNMENT.search(line)

    assert match is not None
    assert PLACEHOLDER.match(match.group("value")) is not None


def test_env_files_and_secret_folders_are_not_tracked() -> None:
    names = [path.relative_to(ROOT).as_posix() for path in tracked_files()]

    assert not [name for name in names if name == ".env" or name.endswith("/.env")]
    assert not [name for name in names if name.startswith("secrets/") or "/secrets/" in name]


def test_gitignore_and_dockerignore_both_exclude_env_and_secrets() -> None:
    gitignore = (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
    dockerignore = (ROOT / ".dockerignore").read_text(encoding="utf-8").splitlines()

    for lines in (gitignore, dockerignore):
        assert ".env" in lines
        assert "secrets/" in lines
