"""`ResticBackupStore`: lệnh `restic` được dựng ra và cách giữ bí mật. Dùng `Runner` giả, không cần
file `restic` thật (CI không cài)."""

import json
import subprocess
from collections.abc import Callable, Mapping, Sequence
from datetime import datetime
from pathlib import Path

import pytest

from stock_analysis.adapters.backup.restic import ResticBackupStore
from stock_analysis.core.errors import BackupError

REPOSITORY = "s3:kho-rat-la.example.invalid/bucket-bi-mat"
PASSWORD = "mat-khau-rat-la-0xBEEF"
OLD = {
    "id": "aaaa1111bbbb2222cccc3333dddd4444",
    "short_id": "aaaa1111",
    "time": "2026-12-19T03:00:01.123456789+07:00",
    "paths": ["/tmp/stage-old"],
}
NEW = {
    "id": "eeee5555ffff6666aaaa7777bbbb8888",
    "short_id": "eeee5555",
    "time": "2026-12-20T03:00:02.987654321+07:00",
    "paths": ["/tmp/stage-new"],
}


class FakeRunner:
    """Thay `subprocess`: trả kết quả theo lệnh con của restic và ghi lại mọi lần gọi."""

    def __init__(self) -> None:
        self.calls: list[tuple[list[str], dict[str, str]]] = []
        self.replies: dict[str, subprocess.CompletedProcess[str]] = {}
        self.raises: dict[str, Exception] = {}

    def reply(self, command: str, *, out: str = "", err: str = "", code: int = 0) -> None:
        self.replies[command] = subprocess.CompletedProcess([], code, out, err)

    def __call__(
        self, argv: Sequence[str], env: Mapping[str, str]
    ) -> "subprocess.CompletedProcess[str]":
        self.calls.append((list(argv), dict(env)))
        command = argv[1]
        if command in self.raises:
            raise self.raises[command]
        return self.replies.get(command, subprocess.CompletedProcess([], 0, "", ""))

    def argv(self, command: str) -> list[list[str]]:
        return [argv for argv, _ in self.calls if argv[1] == command]


@pytest.fixture
def runner() -> FakeRunner:
    found = FakeRunner()
    found.reply("snapshots", out=json.dumps([NEW, OLD]))
    summary = {"message_type": "summary", "snapshot_id": NEW["short_id"], "files_new": 3}
    status = {"message_type": "status", "percent_done": 1}
    found.reply("backup", out="\n".join(json.dumps(line) for line in (status, summary)))
    return found


@pytest.fixture
def store(runner: FakeRunner) -> ResticBackupStore:
    return ResticBackupStore(run=runner, repository=REPOSITORY, password=PASSWORD)


# --- lệnh được dựng ----------------------------------------------------------------------------


def test_backup_runs_restic_backup_on_the_directory_and_returns_the_snapshot(
    store: ResticBackupStore, runner: FakeRunner, tmp_path: Path
) -> None:
    info = store.backup(tmp_path)

    [argv] = runner.argv("backup")
    assert argv[0] == "restic"
    assert str(tmp_path) in argv
    assert "--json" in argv
    assert (info.snapshot_id, info.created_at.date().isoformat()) == ("eeee5555", "2026-12-20")


def test_a_backup_without_a_snapshot_id_in_the_output_is_an_error(
    store: ResticBackupStore, runner: FakeRunner, tmp_path: Path
) -> None:
    runner.reply("backup", out='{"message_type": "status"}')

    with pytest.raises(BackupError, match="snapshot"):
        store.backup(tmp_path)


def test_list_reads_snapshots_oldest_first(store: ResticBackupStore, runner: FakeRunner) -> None:
    found = store.list()

    assert [info.snapshot_id for info in found] == ["aaaa1111", "eeee5555"]
    assert all(isinstance(info.created_at, datetime) for info in found)
    assert all(info.created_at.tzinfo is not None for info in found)
    assert runner.argv("snapshots")[0][:3] == ["restic", "snapshots", "--json"]


def test_restore_the_latest_by_default_into_the_target(
    store: ResticBackupStore, runner: FakeRunner, tmp_path: Path
) -> None:
    store.restore(None, tmp_path / "out")

    [argv] = runner.argv("restore")
    assert argv[:2] == ["restic", "restore"]
    # Lấy thẳng nội dung của thư mục tạm, không kèm đường dẫn tuyệt đối của nó.
    assert argv[2] == "eeee5555:/tmp/stage-new"
    assert argv[argv.index("--target") + 1] == str(tmp_path / "out")


def test_restore_a_chosen_snapshot(
    store: ResticBackupStore, runner: FakeRunner, tmp_path: Path
) -> None:
    store.restore("aaaa1111", tmp_path)

    [argv] = runner.argv("restore")
    assert argv[2] == "aaaa1111:/tmp/stage-old"


def test_restoring_an_unknown_snapshot_is_an_error_and_runs_no_restore(
    store: ResticBackupStore, runner: FakeRunner, tmp_path: Path
) -> None:
    with pytest.raises(BackupError, match="zzzz"):
        store.restore("zzzz", tmp_path)

    assert runner.argv("restore") == []


def test_restoring_from_an_empty_repository_is_an_error(
    store: ResticBackupStore, runner: FakeRunner, tmp_path: Path
) -> None:
    runner.reply("snapshots", out="[]")

    with pytest.raises(BackupError, match="chưa có"):
        store.restore(None, tmp_path)


def test_forget_uses_the_given_policy_and_prunes(
    store: ResticBackupStore, runner: FakeRunner
) -> None:
    store.forget(keep_daily=7, keep_weekly=4, keep_monthly=6)

    [argv] = runner.argv("forget")
    assert argv[:8] == [
        "restic",
        "forget",
        "--keep-daily",
        "7",
        "--keep-weekly",
        "4",
        "--keep-monthly",
        "6",
    ]
    assert "--prune" in argv


def test_check_runs_restic_check(store: ResticBackupStore, runner: FakeRunner) -> None:
    store.check()

    assert runner.argv("check") == [["restic", "check"]]


# --- bí mật ------------------------------------------------------------------------------------


def test_the_repository_and_password_travel_only_in_the_environment(
    store: ResticBackupStore, runner: FakeRunner, tmp_path: Path
) -> None:
    store.backup(tmp_path)
    store.list()
    store.restore(None, tmp_path / "out")
    store.forget(keep_daily=7, keep_weekly=4, keep_monthly=6)
    store.check()

    assert {argv[1] for argv, _ in runner.calls} == {
        "backup",
        "snapshots",
        "restore",
        "forget",
        "check",
    }
    for argv, env in runner.calls:
        text = " ".join(argv)
        assert PASSWORD not in text
        assert REPOSITORY not in text
        assert env == {"RESTIC_REPOSITORY": REPOSITORY, "RESTIC_PASSWORD": PASSWORD}


@pytest.mark.parametrize("command", ["backup", "snapshots", "forget", "check"])
def test_a_restic_failure_becomes_a_backup_error_with_context_and_no_secret(
    store: ResticBackupStore, runner: FakeRunner, tmp_path: Path, command: str
) -> None:
    runner.reply(
        command,
        code=1,
        err=f"Fatal: wrong password {PASSWORD} for repository {REPOSITORY}: không giải mã được",
    )

    actions: dict[str, Callable[[], object]] = {
        "backup": lambda: store.backup(tmp_path),
        "snapshots": store.list,
        "forget": lambda: store.forget(keep_daily=7, keep_weekly=4, keep_monthly=6),
        "check": store.check,
    }

    with pytest.raises(BackupError) as caught:
        actions[command]()

    text = str(caught.value)
    assert f"restic {command}" in text
    assert "mã 1" in text
    assert "không giải mã được" in text
    assert PASSWORD not in text
    assert REPOSITORY not in text


def test_a_secret_in_stdout_is_not_leaked_either(
    store: ResticBackupStore, runner: FakeRunner
) -> None:
    runner.reply("check", code=2, out=f"repository {REPOSITORY} password {PASSWORD}", err="lỗi")

    with pytest.raises(BackupError) as caught:
        store.check()

    assert PASSWORD not in str(caught.value)
    assert REPOSITORY not in str(caught.value)


def test_a_missing_restic_executable_is_a_backup_error(
    store: ResticBackupStore, runner: FakeRunner
) -> None:
    runner.raises["check"] = FileNotFoundError("restic")

    with pytest.raises(BackupError, match="restic"):
        store.check()


def test_a_long_error_output_is_cut_to_its_tail(
    store: ResticBackupStore, runner: FakeRunner
) -> None:
    runner.reply("check", code=1, err="x" * 10_000 + "DONG-CUOI")

    with pytest.raises(BackupError) as caught:
        store.check()

    assert "DONG-CUOI" in str(caught.value)
    assert len(str(caught.value)) < 3_000
