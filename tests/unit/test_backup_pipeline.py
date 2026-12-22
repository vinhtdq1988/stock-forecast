"""`run_backup` và `run_restore`: dựng thư mục tạm, manifest, chính sách giữ, cảnh báo (FR-010)."""

import hashlib
import json
import sqlite3
from collections.abc import Iterator
from datetime import datetime
from pathlib import Path
from typing import Any

import pytest

from stock_analysis.adapters.storage.sqlite.repository import SqliteRepository
from stock_analysis.config.loader import load_config
from stock_analysis.config.schema import AppConfig, BackupConfig
from stock_analysis.core.errors import BackupError
from stock_analysis.pipeline.backup import (
    MANIFEST,
    BackupResult,
    RestoreResult,
    run_backup,
    run_restore,
)
from tests.helpers.clock import VIETNAM, FakeClock
from tests.helpers.directory_backup_store import DirectoryBackupStore
from tests.helpers.pipeline_world import ROOT

NOW = datetime(2026, 12, 21, 3, 0, tzinfo=VIETNAM)


class Project:
    """Một thư mục dự án nhỏ: cấu hình, kho thô, kết quả, cơ sở dữ liệu, và một file `.env`."""

    def __init__(self, base: Path) -> None:
        self.base = base
        storage = load_config(base_dir=ROOT, env={}).storage.model_copy(
            update={
                "db_path": Path("data/db/stock.sqlite"),
                "raw_dir": Path("data/raw"),
                "artifacts_dir": Path("data/artifacts"),
            }
        )
        config = load_config(base_dir=ROOT, env={})
        backup = BackupConfig(enabled=True, keep_daily=7, keep_weekly=4, keep_monthly=6)
        self.config: AppConfig = config.model_copy(update={"storage": storage, "backup": backup})
        self.clock = FakeClock(NOW)
        self.repository = SqliteRepository(base / "data" / "db" / "stock.sqlite")
        self.repository.migrate()
        self.store = DirectoryBackupStore(base / "remote", now=self.clock.now)
        self._write_files()

    def _write_files(self) -> None:
        files = {
            "config/default.yaml": "a: 1\n",
            "config/local.yaml": "backup: {enabled: true}\n",
            "data/raw/cafef/Upto28062024.zip": "raw-bytes",
            "data/artifacts/reports/2024-06-28.md": "# báo cáo\n",
            "data/artifacts/evaluation/run.md": "# chấm điểm\n",
            "data/artifacts/cache/inferred/big.bin": "cache-bytes",
            "data/artifacts/run.lock": "",
            ".env": "RESTIC_PASSWORD=khong-duoc-sao-luu\n",
        }
        for name, text in files.items():
            path = self.base / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")

    def backup(self, **changes: Any) -> BackupResult:
        arguments: dict[str, Any] = {
            "repository": self.repository,
            "store": self.store,
            "config": self.config,
            "base_dir": self.base,
            "clock": self.clock,
        }
        return run_backup(**{**arguments, **changes})


@pytest.fixture
def project(tmp_path: Path) -> Iterator[Project]:
    found = Project(tmp_path / "project")
    yield found
    found.repository.close()


def staged(project: Project, snapshot_id: str = "snap-001") -> Path:
    return project.store.snapshot_dir(snapshot_id)


def relative_files(root: Path) -> set[str]:
    return {path.relative_to(root).as_posix() for path in root.rglob("*") if path.is_file()}


# --- thư mục tạm -------------------------------------------------------------------------------


def test_the_staged_directory_has_the_database_config_raw_store_and_artifacts(
    project: Project,
) -> None:
    project.backup()

    files = relative_files(staged(project))

    assert files >= {
        "db/stock.sqlite",
        "config/default.yaml",
        "config/local.yaml",
        "raw/cafef/Upto28062024.zip",
        "artifacts/reports/2024-06-28.md",
        "artifacts/evaluation/run.md",
        MANIFEST,
    }


def test_the_database_in_the_backup_is_a_readable_snapshot(project: Project) -> None:
    project.backup()

    database = sqlite3.connect(staged(project) / "db" / "stock.sqlite")
    try:
        tables = {row[0] for row in database.execute("SELECT name FROM sqlite_master")}
    finally:
        database.close()
    assert "pipeline_runs" in tables


def test_the_cache_and_the_lock_are_left_out_and_the_env_file_is_never_included(
    project: Project,
) -> None:
    project.backup()

    files = relative_files(staged(project))

    assert not any(name.startswith("artifacts/cache") for name in files)
    assert "artifacts/run.lock" not in files
    assert not any(Path(name).name == ".env" for name in files)
    assert all(
        "khong-duoc-sao-luu" not in (staged(project) / n).read_text("utf-8", "ignore")
        for n in files
        if n != "db/stock.sqlite"
    )


def test_an_env_file_inside_a_backed_up_directory_is_still_left_out(project: Project) -> None:
    (project.base / "config" / ".env").write_text("RESTIC_PASSWORD=bi-mat\n", encoding="utf-8")

    project.backup()

    assert not any(Path(name).name == ".env" for name in relative_files(staged(project)))


def test_the_manifest_has_the_sha256_of_every_file(project: Project) -> None:
    project.backup()
    root = staged(project)

    manifest = json.loads((root / MANIFEST).read_text(encoding="utf-8"))

    listed = manifest["files"]
    assert set(listed) == relative_files(root) - {MANIFEST}
    for name, digest in listed.items():
        assert digest == hashlib.sha256((root / name).read_bytes()).hexdigest()
    assert manifest["created_at"] == NOW.isoformat()


def test_a_missing_raw_directory_is_not_an_error(project: Project) -> None:
    (project.base / "data" / "raw" / "cafef" / "Upto28062024.zip").unlink()
    (project.base / "data" / "raw" / "cafef").rmdir()
    (project.base / "data" / "raw").rmdir()

    project.backup()

    assert "db/stock.sqlite" in relative_files(staged(project))


def test_the_temporary_directory_is_removed_afterwards(project: Project) -> None:
    project.backup()

    assert project.store.last_staged is not None
    assert not project.store.last_staged.exists()


# --- chính sách giữ, nhật ký, cảnh báo ---------------------------------------------------------


def test_a_backup_forgets_by_the_configured_policy_then_checks(project: Project) -> None:
    project.backup()

    assert project.store.names() == ("backup", "forget", "check")
    [_, (_, policy), _] = project.store.calls
    assert policy == {"keep_daily": 7, "keep_weekly": 4, "keep_monthly": 6}


def test_the_policy_comes_from_the_config(project: Project) -> None:
    custom = BackupConfig(enabled=True, keep_daily=3, keep_weekly=2, keep_monthly=1)
    project.backup(config=project.config.model_copy(update={"backup": custom}))

    assert project.store.calls[1][1] == {"keep_daily": 3, "keep_weekly": 2, "keep_monthly": 1}


def test_success_writes_an_ok_row_and_closes_the_failure_alert(project: Project) -> None:
    project.repository.raise_alert("backup_failed", "backup", "lần trước lỗi", at=NOW)

    project.backup()

    [row] = project.repository.list_runs(step="backup")
    assert (row.status, row.symbol, row.trigger) == ("ok", "*", "manual")
    assert "snap-001" in (row.message or "")
    assert project.repository.list_alerts() == []
    [closed] = project.repository.list_alerts(include_resolved=True)
    assert closed.resolution == "auto"


@pytest.mark.parametrize("failing", ["backup", "forget", "check"])
def test_a_failing_store_gives_a_backup_error_a_failed_row_and_an_alert(
    project: Project, failing: str
) -> None:
    project.store.fail_on = {failing}

    with pytest.raises(BackupError, match=failing):
        project.backup()

    [row] = project.repository.list_runs(step="backup")
    assert row.status == "failed"
    assert failing in (row.message or "")
    [alert] = project.repository.list_alerts()
    assert (alert.kind, alert.subject, alert.occurrences) == ("backup_failed", "backup", 1)
    assert failing in alert.message


def test_a_second_failure_adds_to_the_same_alert(project: Project) -> None:
    project.store.fail_on = {"backup"}
    for _ in range(2):
        with pytest.raises(BackupError):
            project.backup()

    [alert] = project.repository.list_alerts()
    assert alert.occurrences == 2


def test_an_unexpected_error_is_wrapped_as_a_backup_error(
    project: Project, monkeypatch: pytest.MonkeyPatch
) -> None:
    def full_disk(to: Path) -> None:
        raise OSError("hết dung lượng")

    monkeypatch.setattr(project.repository, "snapshot", full_disk)

    with pytest.raises(BackupError, match="hết dung lượng"):
        project.backup()

    assert project.repository.list_runs(step="backup")[0].status == "failed"


def test_the_temporary_directory_is_removed_after_a_failure_too(project: Project) -> None:
    project.store.fail_on = {"forget"}

    with pytest.raises(BackupError):
        project.backup()

    assert project.store.last_staged is not None
    assert not project.store.last_staged.exists()


# --- khôi phục ---------------------------------------------------------------------------------


def restore(project: Project, target: Path, **changes: Any) -> RestoreResult:
    arguments: dict[str, Any] = {"store": project.store, "to": target}
    return run_restore(**{**arguments, **changes})


def test_a_restore_brings_back_every_file_and_checks_the_manifest(
    project: Project, tmp_path: Path
) -> None:
    project.backup()
    target = tmp_path / "restored"

    result = restore(project, target)

    assert relative_files(target) == relative_files(staged(project))
    assert (result.snapshot_id, result.files) == ("snap-001", len(relative_files(target)) - 1)


def test_a_restore_into_an_existing_empty_directory_works(project: Project, tmp_path: Path) -> None:
    project.backup()
    target = tmp_path / "empty"
    target.mkdir()

    restore(project, target)

    assert (target / MANIFEST).exists()


def test_a_restore_can_pick_an_older_snapshot(project: Project, tmp_path: Path) -> None:
    project.backup()
    (project.base / "config" / "default.yaml").write_text("a: 2\n", encoding="utf-8")
    project.backup()
    target = tmp_path / "restored"

    restore(project, target, snapshot_id="snap-001")

    assert (target / "config" / "default.yaml").read_text(encoding="utf-8") == "a: 1\n"


def test_a_modified_file_is_caught_by_the_manifest(project: Project, tmp_path: Path) -> None:
    project.backup()
    (staged(project) / "config" / "default.yaml").write_text("a: 999\n", encoding="utf-8")

    with pytest.raises(BackupError, match=r"config/default\.yaml"):
        restore(project, tmp_path / "restored")


def test_a_missing_file_is_caught_by_the_manifest(project: Project, tmp_path: Path) -> None:
    project.backup()
    (staged(project) / "raw" / "cafef" / "Upto28062024.zip").unlink()

    with pytest.raises(BackupError, match=r"Upto28062024\.zip"):
        restore(project, tmp_path / "restored")


def test_a_snapshot_without_a_manifest_is_refused(project: Project, tmp_path: Path) -> None:
    project.backup()
    (staged(project) / MANIFEST).unlink()

    with pytest.raises(BackupError, match=MANIFEST):
        restore(project, tmp_path / "restored")


def test_a_non_empty_target_is_refused_before_anything_is_fetched(
    project: Project, tmp_path: Path
) -> None:
    project.backup()
    target = tmp_path / "busy"
    target.mkdir()
    (target / "keep.txt").write_text("giữ", encoding="utf-8")

    with pytest.raises(BackupError, match="không rỗng"):
        restore(project, target)

    assert "restore" not in project.store.names()
    assert [path.name for path in target.iterdir()] == ["keep.txt"]


def test_a_target_that_is_a_file_is_refused(project: Project, tmp_path: Path) -> None:
    project.backup()
    target = tmp_path / "file.txt"
    target.write_text("x", encoding="utf-8")

    with pytest.raises(BackupError):
        restore(project, target)
