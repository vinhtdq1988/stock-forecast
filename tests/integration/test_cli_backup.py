"""`sa backup run|list|restore|verify` với kho sao lưu giả."""

import json
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner, Result

from stock_analysis.cli.app import app
from stock_analysis.cli.composition import AppContext
from stock_analysis.reporting.disclaimer import ENGLISH, VIETNAMESE
from tests.helpers.clock import FakeClock
from tests.helpers.directory_backup_store import DirectoryBackupStore


def sa(config: Path, *args: str) -> Result:
    return CliRunner().invoke(app, [*args, "--config", str(config)])


def sa_json(config: Path, *args: str) -> tuple[int, dict[str, Any]]:
    result = sa(config, *args, "--json")
    return result.exit_code, json.loads(result.stdout)


@pytest.fixture
def store(
    tmp_path: Path,
    temp_config: Path,
    clock: FakeClock,
    fixed_clock: Callable[[datetime], None],
    monkeypatch: pytest.MonkeyPatch,
) -> DirectoryBackupStore:
    """Mọi lệnh dùng một kho giả chép thư mục."""
    fake = DirectoryBackupStore(tmp_path / "remote", now=clock.now)
    monkeypatch.setattr(AppContext, "backup_store", lambda self: fake)
    return fake


def test_run_makes_a_snapshot_and_reports_it_with_the_disclaimer(
    temp_config: Path, store: DirectoryBackupStore
) -> None:
    code, payload = sa_json(temp_config, "backup", "run")

    assert (code, payload["status"], payload["errors"]) == (0, "ok", [])
    [item] = payload["items"]
    assert item["snapshot_id"] == "snap-001"
    assert item["files"] > 0
    assert payload["disclaimer"] == {"vi": VIETNAMESE, "en": ENGLISH}
    assert store.names() == ("backup", "forget", "check")


def test_the_screen_names_the_snapshot(temp_config: Path, store: DirectoryBackupStore) -> None:
    screen = sa(temp_config, "backup", "run")

    assert screen.exit_code == 0
    assert "snap-001" in screen.stdout
    assert VIETNAMESE in screen.stdout


def test_run_also_works_while_the_scheduled_backup_is_off(
    temp_config: Path, store: DirectoryBackupStore
) -> None:
    # Mặc định `backup.enabled` là false: tắt sao lưu tự động, không cấm chạy tay.
    assert sa(temp_config, "backup", "run").exit_code == 0


def test_list_shows_every_snapshot(temp_config: Path, store: DirectoryBackupStore) -> None:
    sa(temp_config, "backup", "run")
    sa(temp_config, "backup", "run")

    code, payload = sa_json(temp_config, "backup", "list")

    assert code == 0
    assert [item["snapshot_id"] for item in payload["items"]] == ["snap-001", "snap-002"]
    assert payload["disclaimer"]["vi"] == VIETNAMESE


def test_list_of_an_empty_repository_says_so(
    temp_config: Path, store: DirectoryBackupStore
) -> None:
    screen = sa(temp_config, "backup", "list")

    assert screen.exit_code == 0
    assert "chưa có snapshot" in screen.stdout.lower()


def test_restore_puts_the_latest_snapshot_into_an_empty_directory(
    temp_config: Path, store: DirectoryBackupStore, tmp_path: Path
) -> None:
    sa(temp_config, "backup", "run")
    target = tmp_path / "restored"

    code, payload = sa_json(temp_config, "backup", "restore", "--to", str(target))

    assert (code, payload["status"]) == (0, "ok")
    assert payload["items"][0]["snapshot_id"] == "snap-001"
    assert (target / "manifest.json").exists()
    assert (target / "db").is_dir()


def test_restore_can_pick_a_snapshot(
    temp_config: Path, store: DirectoryBackupStore, tmp_path: Path
) -> None:
    sa(temp_config, "backup", "run")
    sa(temp_config, "backup", "run")

    code, payload = sa_json(
        temp_config, "backup", "restore", "--to", str(tmp_path / "old"), "--snapshot", "snap-001"
    )

    assert code == 0
    assert payload["items"][0]["snapshot_id"] == "snap-001"


def test_restore_into_a_non_empty_directory_fails_and_changes_nothing(
    temp_config: Path, store: DirectoryBackupStore, tmp_path: Path
) -> None:
    sa(temp_config, "backup", "run")
    target = tmp_path / "busy"
    target.mkdir()
    (target / "keep.txt").write_text("giữ", encoding="utf-8")

    code, payload = sa_json(temp_config, "backup", "restore", "--to", str(target))

    assert (code, payload["status"]) == (3, "failed")
    assert "không rỗng" in payload["errors"][0]["message"]
    assert [path.name for path in target.iterdir()] == ["keep.txt"]


def test_restore_needs_a_target(temp_config: Path, store: DirectoryBackupStore) -> None:
    assert sa(temp_config, "backup", "restore").exit_code == 2


def test_verify_checks_the_repository(temp_config: Path, store: DirectoryBackupStore) -> None:
    sa(temp_config, "backup", "run")

    code, payload = sa_json(temp_config, "backup", "verify")

    assert (code, payload["status"]) == (0, "ok")
    assert payload["items"][0]["snapshots"] == 1
    assert "check" in store.names()


def test_verify_fails_when_the_repository_is_broken(
    temp_config: Path, store: DirectoryBackupStore
) -> None:
    store.fail_on = {"check"}

    code, payload = sa_json(temp_config, "backup", "verify")

    assert (code, payload["status"]) == (3, "failed")
    assert "check" in payload["errors"][0]["message"]


def test_a_failing_backup_exits_with_3_and_leaves_an_open_alert(
    temp_config: Path, store: DirectoryBackupStore
) -> None:
    store.fail_on = {"backup"}

    code, payload = sa_json(temp_config, "backup", "run")
    _, alerts = sa_json(temp_config, "alerts", "list")

    assert (code, payload["status"]) == (3, "failed")
    assert [item["kind"] for item in alerts["items"]] == ["backup_failed"]


# --- thiếu cấu hình kho ------------------------------------------------------------------------


@pytest.fixture
def real_store(
    temp_config: Path,
    clock: FakeClock,
    fixed_clock: Callable[[datetime], None],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Không thay kho giả: dùng đường dựng kho thật, với môi trường do test đặt."""
    monkeypatch.delenv("RESTIC_REPOSITORY", raising=False)
    monkeypatch.delenv("RESTIC_PASSWORD", raising=False)


@pytest.mark.parametrize("command", ["run", "list", "verify"])
def test_without_the_repository_variables_it_names_both_and_exits_with_2(
    temp_config: Path, real_store: None, command: str
) -> None:
    code, payload = sa_json(temp_config, "backup", command)

    assert (code, payload["status"]) == (2, "failed")
    message = payload["errors"][0]["message"]
    assert "RESTIC_REPOSITORY" in message
    assert "RESTIC_PASSWORD" in message


def test_with_only_the_password_it_names_the_repository_only(
    temp_config: Path, real_store: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("RESTIC_PASSWORD", "mat-khau-khong-duoc-in-ra")

    result = sa(temp_config, "backup", "list")

    assert result.exit_code == 2
    assert "RESTIC_REPOSITORY" in result.output
    assert "RESTIC_PASSWORD" not in result.output
    assert "mat-khau-khong-duoc-in-ra" not in result.output


def test_with_only_the_repository_it_names_the_password_only(
    temp_config: Path, real_store: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("RESTIC_REPOSITORY", "s3:dia-chi-khong-duoc-in-ra")

    result = sa(temp_config, "backup", "list")

    assert result.exit_code == 2
    assert "RESTIC_PASSWORD" in result.output
    assert "dia-chi-khong-duoc-in-ra" not in result.output
