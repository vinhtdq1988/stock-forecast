"""Sao lưu rồi khôi phục lên thư mục trống cho đúng dữ liệu cũ (tiêu chí 3, SC-007, kho giả)."""

import hashlib
import sqlite3
from collections.abc import Iterator
from pathlib import Path

import pytest

from stock_analysis.adapters.storage.sqlite.repository import SqliteRepository
from stock_analysis.core.errors import BackupError
from stock_analysis.pipeline.backup import MANIFEST, run_backup, run_restore
from tests.helpers.backtest_world import BacktestWorld
from tests.helpers.directory_backup_store import DirectoryBackupStore
from tests.helpers.evaluation_world import build_template, copy_world, evaluate

TABLES = ("forecasts", "forecast_outcomes", "signal_outcomes", "baseline_outcomes")


@pytest.fixture(scope="module")
def template(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return build_template(tmp_path_factory.mktemp("backup") / "template")


@pytest.fixture
def world(template: Path, tmp_path: Path) -> Iterator[BacktestWorld]:
    found = copy_world(template, tmp_path / "world")
    # Báo cáo nằm dưới `artifacts/`, nơi `run_backup` lấy.
    evaluate(found, reports_dir=found.directory / "artifacts" / "reports")
    yield found
    found.repository.close()


def table_hash(connection: sqlite3.Connection, table: str) -> tuple[int, str]:
    """Số dòng và mã băm của toàn bộ nội dung bảng, theo thứ tự ổn định."""
    # `table` là hằng số trong test, không lấy từ dữ liệu vào.
    rows = connection.execute(f"SELECT * FROM {table} ORDER BY 1, 2").fetchall()
    digest = hashlib.sha256(repr([tuple(row) for row in rows]).encode("utf-8")).hexdigest()
    return len(rows), digest


def file_hashes(root: Path) -> dict[str, str]:
    return {
        path.relative_to(root).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(root.rglob("*"))
        if path.is_file()
    }


def backup(world: BacktestWorld, tmp_path: Path) -> DirectoryBackupStore:
    project = tmp_path / "project"
    (project / "config").mkdir(parents=True)
    (project / "config" / "default.yaml").write_text("a: 1\n", encoding="utf-8")
    store = DirectoryBackupStore(tmp_path / "remote", now=world.clock.now)
    run_backup(
        repository=world.repository,
        store=store,
        config=world.config,
        base_dir=project,
        clock=world.clock,
    )
    return store


def test_a_restore_gives_back_every_table_and_every_report_unchanged(
    world: BacktestWorld, tmp_path: Path
) -> None:
    store = backup(world, tmp_path)
    target = tmp_path / "clean-machine"

    result = run_restore(store=store, to=target)

    assert result.snapshot_id == "snap-001"
    restored = sqlite3.connect(target / "db" / "db.sqlite")
    try:
        for table in TABLES:
            original = table_hash(world.repository.connection, table)
            assert original[0] > 0, f"bảng {table} trống nên so sánh không có nghĩa"
            assert table_hash(restored, table) == original
    finally:
        restored.close()
    source_reports = file_hashes(world.directory / "artifacts" / "reports")
    assert source_reports, "chưa có báo cáo nào để so"
    assert file_hashes(target / "artifacts" / "reports") == source_reports


def test_the_restored_database_answers_with_the_old_results(
    world: BacktestWorld, tmp_path: Path
) -> None:
    store = backup(world, tmp_path)
    target = tmp_path / "clean-machine"
    run_restore(store=store, to=target)

    restored = SqliteRepository(target / "db" / "db.sqlite")
    try:
        assert restored.load_forecasts() == world.repository.load_forecasts()
        assert restored.load_outcomes() == world.repository.load_outcomes()
        assert restored.scoring_forecasts() == world.repository.scoring_forecasts()
    finally:
        restored.close()


def test_the_backup_has_the_config_and_never_the_env_file(
    world: BacktestWorld, tmp_path: Path
) -> None:
    (tmp_path / "project").mkdir()
    (tmp_path / "project" / ".env").write_text("RESTIC_PASSWORD=bi-mat\n", encoding="utf-8")
    store = backup(world, tmp_path)
    target = tmp_path / "clean-machine"

    run_restore(store=store, to=target)

    assert (target / "config" / "default.yaml").read_text(encoding="utf-8") == "a: 1\n"
    assert not [path for path in target.rglob("*") if path.name == ".env"]


def test_a_report_changed_after_the_backup_is_caught_by_the_manifest(
    world: BacktestWorld, tmp_path: Path
) -> None:
    store = backup(world, tmp_path)
    [report, *_] = sorted((store.snapshot_dir("snap-001") / "artifacts" / "reports").rglob("*.md"))
    report.write_text(report.read_text(encoding="utf-8") + "\nđã bị sửa\n", encoding="utf-8")

    with pytest.raises(BackupError, match="reports"):
        run_restore(store=store, to=tmp_path / "clean-machine")


def test_the_manifest_is_in_the_backup_and_lists_the_database(
    world: BacktestWorld, tmp_path: Path
) -> None:
    store = backup(world, tmp_path)

    manifest = (store.snapshot_dir("snap-001") / MANIFEST).read_text(encoding="utf-8")

    assert "db/db.sqlite" in manifest
