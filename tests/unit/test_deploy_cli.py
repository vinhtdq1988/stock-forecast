"""Tham số của `scripts/deploy.py`: `--install-docker`, `--harden`, `--confirm-harden`,
`--dry-run`, `--record-info`."""

from collections.abc import Iterator
from pathlib import Path

import pytest

from stock_analysis.logging_setup import clear_secret_values
from stock_analysis.ops.deploy.cli import Dependencies, main
from stock_analysis.ops.deploy.flow import Release
from stock_analysis.ops.deploy.remote import DeployError, Remote
from stock_analysis.ops.deploy.settings import DeploySettings
from tests.helpers.fake_remote import GIB_KB, FakeRemote, healthy_server
from tests.helpers.pipeline_world import ROOT

HOST = "203.0.113.77"
USER = "van-hanh-vien-la"
PASSWORD = "Mat-khau-rat-la-9f3"
ENVIRON = {"STOCK_IP": HOST, "STOCK_USER": USER, "STOCK_PASS": PASSWORD}
COMMIT = "0123456789abcdef0123456789abcdef01234567"
INFO_BEGIN = "<!-- vps-info:begin -->"
INFO_END = "<!-- vps-info:end -->"
DOC = (
    f"# Vận hành\n\n## Thông tin VPS\n\n{INFO_BEGIN}\n(chưa ghi)\n{INFO_END}\n\n"
    "## Khác\n\nnội dung\n"
)


class Harness:
    """Một lần chạy `main` với máy chủ giả. `connections` ghi cách từng kết nối được mở."""

    def __init__(self, tmp_path: Path, remote: FakeRemote | None = None) -> None:
        self.remote = remote or healthy_server()
        self.docs = tmp_path / "operations.md"
        self.docs.write_text(DOC, encoding="utf-8")
        self.connections: list[tuple[DeploySettings, str | None]] = []
        self.questions: list[str] = []
        self.answer = ""
        self.key_remotes: list[FakeRemote] = []
        public = tmp_path / "id_test.pub"
        public.write_text("ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAItest test\n", encoding="utf-8")
        self.public_key = public

    def connect(self, settings: DeploySettings, key_file: str | None) -> Remote:
        self.connections.append((settings, key_file))
        if key_file is None:
            return self.remote
        fresh = healthy_server()
        self.key_remotes.append(fresh)
        return fresh

    def ask(self, prompt: str) -> str:
        self.questions.append(prompt)
        return self.answer

    def dependencies(self) -> Dependencies:
        return Dependencies(
            connect=self.connect,
            make_release=lambda: Release(commit=COMMIT, archive=b"tar"),
            ask=self.ask,
            repo_root=ROOT,
            docs_path=self.docs,
        )

    def run(self, *arguments: str, environ: dict[str, str] | None = None) -> int:
        return main(
            [*arguments, "--public-key", str(self.public_key)],
            environ=ENVIRON if environ is None else environ,
            dependencies=self.dependencies(),
        )


@pytest.fixture(autouse=True)
def clean_registry() -> Iterator[None]:
    clear_secret_values()
    yield
    clear_secret_values()


@pytest.fixture
def harness(tmp_path: Path) -> Harness:
    return Harness(tmp_path)


# --- không tham số: cài đầy đủ ----------------------------------------------------------------


def test_with_no_option_it_deploys_and_does_not_touch_ssh(harness: Harness) -> None:
    code = harness.run()

    assert code == 0
    assert harness.remote.ran("docker compose up -d")
    assert not harness.remote.ran("sshd")
    assert not harness.remote.ran("ufw")
    assert harness.remote.closed


def test_missing_variables_stop_before_connecting_and_name_them(
    harness: Harness, capsys: pytest.CaptureFixture[str]
) -> None:
    code = harness.run(environ={"STOCK_IP": HOST})

    err = capsys.readouterr().err
    assert code == 2
    assert "STOCK_USER" in err
    assert "STOCK_PASS" in err
    assert HOST not in err
    assert harness.connections == []


def test_the_restic_variables_are_written_to_the_server_env_file(harness: Harness) -> None:
    environ = {
        **ENVIRON,
        "RESTIC_REPOSITORY": "s3:https://kho.example/b",
        "RESTIC_PASSWORD": "mk-9x",
    }

    harness.run(environ=environ)

    staged = next(path for path in harness.remote.files if path.endswith(".env"))
    text = harness.remote.files[staged][0].decode("utf-8")
    assert "RESTIC_REPOSITORY='s3:https://kho.example/b'" in text
    assert "STOCK_PASS" not in text
    assert PASSWORD not in text


def test_a_failing_deploy_returns_1_and_still_closes_the_connection(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    harness = Harness(tmp_path, healthy_server(mem_kib=GIB_KB))

    code = harness.run()

    assert code == 1
    assert "thiếu RAM" in capsys.readouterr().err
    assert harness.remote.closed


# --- --dry-run ---------------------------------------------------------------------------------


def test_dry_run_runs_only_the_preflight(harness: Harness) -> None:
    code = harness.run("--dry-run")

    assert code == 0
    assert harness.remote.commands
    assert not any(
        word in command
        for command in harness.remote.commands
        for word in ("mkdir", "compose up", "compose build", "tar ", "rm ")
    )
    assert harness.remote.files == {}


def test_dry_run_prints_every_check(harness: Harness, capsys: pytest.CaptureFixture[str]) -> None:
    harness.run("--dry-run")

    out = capsys.readouterr().out
    for name in ("RAM", "CPU", "đĩa", "Docker", "cổng"):
        assert name in out


def test_dry_run_with_a_failed_check_returns_1(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    harness = Harness(tmp_path, healthy_server(cpus=1))

    code = harness.run("--dry-run")

    assert code == 1
    assert "thiếu CPU" in capsys.readouterr().err


# --- --install-docker --------------------------------------------------------------------------


def test_install_docker_is_passed_to_the_flow(tmp_path: Path) -> None:
    remote = healthy_server(docker=False, compose=False)
    remote.after(
        "stock-analysis-install-docker.sh",
        lambda: remote.prepend(
            "docker --version", stdout="Docker version 27.3.1, build x\n"
        ).prepend("docker compose version", stdout="Docker Compose version v2.29.7\n"),
    )
    harness = Harness(tmp_path, remote)

    code = harness.run("--install-docker")

    assert code == 0
    assert remote.ran("stock-analysis-install-docker.sh")


def test_without_install_docker_a_missing_docker_returns_1(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    harness = Harness(tmp_path, healthy_server(docker=False, compose=False))

    code = harness.run()

    assert code == 1
    assert "--install-docker" in capsys.readouterr().err


# --- --harden ----------------------------------------------------------------------------------


def test_harden_asks_the_operator_and_does_nothing_on_any_other_answer(harness: Harness) -> None:
    harness.answer = "không"

    code = harness.run("--harden")

    assert code == 1
    assert len(harness.questions) == 1
    assert not harness.remote.ran("sshd")
    assert not harness.remote.ran("ufw")
    assert len(harness.connections) == 1  # không mở kết nối khóa


def test_harden_runs_after_the_operator_types_the_confirmation(harness: Harness) -> None:
    harness.answer = "GIA CO"

    code = harness.run("--harden")

    assert code == 0
    assert harness.remote.ran("sshd -t")
    assert harness.remote.index_of("docker compose up -d") < harness.remote.index_of("sshd -t")
    assert [key_file is not None for _, key_file in harness.connections] == [False, True, True]


def test_confirm_harden_skips_the_question(harness: Harness) -> None:
    code = harness.run("--harden", "--confirm-harden")

    assert code == 0
    assert harness.questions == []
    assert harness.remote.ran("sshd -t")


def test_confirm_harden_alone_does_not_harden(harness: Harness) -> None:
    harness.run("--confirm-harden")

    assert not harness.remote.ran("sshd")


def test_harden_uses_the_private_key_next_to_the_public_key(harness: Harness) -> None:
    harness.run("--harden", "--confirm-harden")

    key_files = [key_file for _, key_file in harness.connections if key_file is not None]
    assert key_files
    assert all(key_file == str(harness.public_key.with_suffix("")) for key_file in key_files)


def test_harden_does_not_run_when_the_deploy_failed(tmp_path: Path) -> None:
    harness = Harness(tmp_path, healthy_server(cpus=1))

    code = harness.run("--harden", "--confirm-harden")

    assert code == 1
    assert not harness.remote.ran("sshd")


def test_a_missing_public_key_stops_before_connecting(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    harness = Harness(tmp_path)
    harness.public_key.unlink()

    code = harness.run("--harden", "--confirm-harden")

    assert code == 2
    assert "--public-key" in capsys.readouterr().err
    assert harness.connections == []


# --- --record-info -----------------------------------------------------------------------------


def block(harness: Harness) -> str:
    text = harness.docs.read_text(encoding="utf-8")
    return text[text.index(INFO_BEGIN) : text.index(INFO_END)]


def test_record_info_fills_the_vps_block_with_the_facts(harness: Harness) -> None:
    code = harness.run("--dry-run", "--record-info")

    assert code == 0
    info = block(harness)
    assert "Ubuntu 24.04.1 LTS" in info
    assert "2 vCPU" in info
    assert "3,8 GiB" in info
    assert "80,0 GiB" in info
    assert "27.3.1" in info
    assert "(chưa ghi)" not in info


def test_record_info_never_writes_the_address_or_the_user(harness: Harness) -> None:
    harness.run("--dry-run", "--record-info")

    text = harness.docs.read_text(encoding="utf-8")
    assert HOST not in text
    assert USER not in text
    assert PASSWORD not in text


def test_record_info_replaces_the_block_instead_of_adding_another(harness: Harness) -> None:
    harness.run("--dry-run", "--record-info")
    harness.run("--dry-run", "--record-info")

    text = harness.docs.read_text(encoding="utf-8")
    assert text.count(INFO_BEGIN) == 1
    assert text.count(INFO_END) == 1
    assert "## Khác\n\nnội dung" in text


def test_without_record_info_the_docs_are_left_alone(harness: Harness) -> None:
    harness.run("--dry-run")

    assert harness.docs.read_text(encoding="utf-8") == DOC


def test_record_info_adds_a_section_when_the_markers_are_missing(harness: Harness) -> None:
    harness.docs.write_text("# Vận hành\n", encoding="utf-8")

    harness.run("--dry-run", "--record-info")

    text = harness.docs.read_text(encoding="utf-8")
    assert INFO_BEGIN in text
    assert "Ubuntu 24.04.1 LTS" in text
    assert text.startswith("# Vận hành\n")


# --- kết nối lỗi -------------------------------------------------------------------------------


def test_a_connection_failure_is_reported_without_the_address(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    harness = Harness(tmp_path)

    def refuse(settings: DeploySettings, key_file: str | None) -> Remote:
        raise DeployError(f"Không kết nối được tới máy chủ ({HOST}) bằng {USER}")

    dependencies = harness.dependencies()
    broken = Dependencies(
        connect=refuse,
        make_release=dependencies.make_release,
        ask=dependencies.ask,
        repo_root=dependencies.repo_root,
        docs_path=dependencies.docs_path,
    )

    code = main(["--dry-run"], environ=ENVIRON, dependencies=broken)

    captured = capsys.readouterr()
    assert code == 1
    for stream in (captured.out, captured.err):
        assert HOST not in stream
        assert USER not in stream
    assert "máy chủ" in captured.err


def test_unknown_options_are_a_usage_error(harness: Harness) -> None:
    assert harness.run("--khong-co") == 2
