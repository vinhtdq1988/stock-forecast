"""Sao lưu và khôi phục (FR-010).

`run_backup` dựng một thư mục tạm gồm bản chụp cơ sở dữ liệu, `config/`, kho thô và
`data/artifacts` (trừ `cache/`), ghi `manifest.json` (sha256 từng file), đẩy lên `BackupStore`,
rồi áp chính sách giữ bản và kiểm tra kho. Bí mật như `.env` không bao giờ vào bản sao lưu.

`run_restore` lấy snapshot về một thư mục rỗng và đối chiếu từng file với `manifest.json`.
"""

import hashlib
import json
import logging
import shutil
import tempfile
from collections.abc import Callable, Collection
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from stock_analysis.config.schema import AppConfig
from stock_analysis.core import run_context
from stock_analysis.core.errors import BackupError
from stock_analysis.core.models import ALL_SYMBOLS, RunRecord, RunStatus, Trigger
from stock_analysis.core.ports import BackupRepository, BackupStore, Clock, SnapshotInfo

logger = logging.getLogger(__name__)

STEP = "backup"
MANIFEST = "manifest.json"
MANIFEST_VERSION = 1
# Không bao giờ đưa vào bản sao lưu, ở bất kỳ thư mục nào.
SECRET_FILES = frozenset({".env"})
# Trong `data/artifacts`: bộ nhớ tạm, khóa chạy và nhịp tim của vòng lặp đều tạo lại được.
SKIPPED_ARTIFACTS = frozenset({"cache", "run.lock", "loop.heartbeat"})
# Số vấn đề tối đa nêu trong thông báo lỗi khi khôi phục.
MAX_LISTED = 5


@dataclass(frozen=True)
class BackupResult:
    """Snapshot vừa tạo và số file trong đó (không tính `manifest.json`)."""

    snapshot: SnapshotInfo
    files: int

    @property
    def snapshot_id(self) -> str:
        return self.snapshot.snapshot_id


@dataclass(frozen=True)
class RestoreResult:
    """Snapshot đã khôi phục, số file đã đối chiếu và thư mục đích."""

    snapshot_id: str
    files: int
    target: Path


def file_sha256(path: Path) -> str:
    """Mã băm sha256 của một file, đọc từng khối để không nạp cả file vào bộ nhớ."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def _ignore(skipped_here: Collection[str], root: Path) -> Callable[[str, list[str]], set[str]]:
    """Hàm `ignore` của `shutil.copytree`: bỏ file bí mật, và `skipped_here` ở thư mục `root`."""

    def ignore(directory: str, names: list[str]) -> set[str]:
        skipped = {name for name in names if name in SECRET_FILES}
        if Path(directory) == root:
            skipped |= {name for name in names if name in skipped_here}
        return skipped

    return ignore


def _copy(source: Path, target: Path, *, skip_at_root: Collection[str] = ()) -> None:
    """Chép cả thư mục `source`; thư mục chưa có thì bỏ qua."""
    if source.is_dir():
        shutil.copytree(source, target, ignore=_ignore(skip_at_root, source))


def _manifest(staging: Path, *, created_at: str) -> dict[str, Any]:
    files = {
        path.relative_to(staging).as_posix(): file_sha256(path)
        for path in sorted(staging.rglob("*"))
        if path.is_file() and path.name != MANIFEST
    }
    return {"version": MANIFEST_VERSION, "created_at": created_at, "files": files}


def _stage(
    staging: Path,
    *,
    repository: BackupRepository,
    config: AppConfig,
    base_dir: Path,
    created_at: str,
) -> int:
    """Dựng nội dung bản sao lưu trong `staging`; trả số file."""
    storage = config.storage
    repository.snapshot(staging / "db" / Path(storage.db_path).name)
    _copy(base_dir / "config", staging / "config")
    _copy(base_dir / storage.raw_dir, staging / "raw")
    _copy(
        base_dir / storage.artifacts_dir,
        staging / "artifacts",
        skip_at_root=SKIPPED_ARTIFACTS,
    )
    manifest = _manifest(staging, created_at=created_at)
    (staging / MANIFEST).write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8"
    )
    return len(manifest["files"])


def run_backup(
    *,
    repository: BackupRepository,
    store: BackupStore,
    config: AppConfig,
    base_dir: Path,
    clock: Clock,
    trigger: Trigger = "manual",
) -> BackupResult:
    """Sao lưu một lần. Thành công thì ghi dòng `backup` `ok` và đóng cảnh báo `backup_failed`.

    Lỗi bất kỳ thì ghi dòng `failed`, mở (hoặc cập nhật) cảnh báo `backup_failed` rồi ném
    `BackupError`. Thư mục tạm luôn được xóa.
    """
    run_id = run_context.current().run_id or run_context.start_run()
    started_at = clock.now()
    policy = config.backup

    def log(status: RunStatus, text: str) -> None:
        repository.save_run(
            RunRecord(
                run_id=run_id,
                step=STEP,
                symbol=ALL_SYMBOLS,
                trigger=trigger,
                status=status,
                started_at=started_at,
                finished_at=clock.now(),
                message=text,
            )
        )

    try:
        with tempfile.TemporaryDirectory(prefix="stock-analysis-backup-") as name:
            staging = Path(name)
            files = _stage(
                staging,
                repository=repository,
                config=config,
                base_dir=base_dir,
                created_at=started_at.isoformat(),
            )
            snapshot = store.backup(staging)
            store.forget(
                keep_daily=policy.keep_daily,
                keep_weekly=policy.keep_weekly,
                keep_monthly=policy.keep_monthly,
            )
            store.check()
    except Exception as error:
        failure = error if isinstance(error, BackupError) else _wrapped(error)
        logger.error("sao lưu lỗi: %s", failure, extra={"event": "backup_failed"})
        log("failed", str(failure))
        repository.raise_alert("backup_failed", "backup", f"Sao lưu lỗi: {failure}", at=clock.now())
        if failure is error:
            raise
        raise failure from error
    log("ok", f"snapshot {snapshot.snapshot_id}; {files} file")
    repository.resolve_alerts("backup_failed", None, at=clock.now())
    return BackupResult(snapshot, files)


def _wrapped(error: Exception) -> BackupError:
    return BackupError(f"Sao lưu không làm được: {type(error).__name__}: {error}")


def _check_target(to: Path) -> None:
    if not to.exists():
        return
    if not to.is_dir():
        raise BackupError(f"Đích khôi phục {to} không phải thư mục")
    if any(to.iterdir()):
        raise BackupError(f"Thư mục đích {to} không rỗng; khôi phục không được ghi đè dữ liệu")


def _problems(root: Path) -> tuple[list[str], int]:
    """Các chỗ không khớp giữa `manifest.json` và nội dung thật của `root`, và số file đã khai."""
    manifest_file = root / MANIFEST
    if not manifest_file.is_file():
        raise BackupError(f"Bản sao lưu không có {MANIFEST}, không kiểm tra được nội dung")
    try:
        listed: dict[str, str] = json.loads(manifest_file.read_text(encoding="utf-8"))["files"]
    except (ValueError, KeyError, TypeError) as error:
        raise BackupError(f"{MANIFEST} không đọc được: {error}") from error
    problems = []
    for name, digest in sorted(listed.items()):
        path = root / name
        if not path.is_file():
            problems.append(f"thiếu {name}")
        elif file_sha256(path) != digest:
            problems.append(f"bị sửa {name}")
    present = {
        path.relative_to(root).as_posix()
        for path in root.rglob("*")
        if path.is_file() and path.name != MANIFEST
    }
    problems += [f"thừa {name}" for name in sorted(present - set(listed))]
    return problems, len(listed)


def run_restore(*, store: BackupStore, to: Path, snapshot_id: str | None = None) -> RestoreResult:
    """Khôi phục snapshot (mặc định: mới nhất) vào `to`, rồi đối chiếu từng file với manifest.

    Thư mục đích phải chưa có hoặc rỗng, để khôi phục không bao giờ ghi đè dữ liệu đang dùng.
    """
    _check_target(to)
    store.restore(snapshot_id, to)
    problems, count = _problems(to)
    if problems:
        shown = "; ".join(problems[:MAX_LISTED])
        more = f" (và {len(problems) - MAX_LISTED} chỗ khác)" if len(problems) > MAX_LISTED else ""
        raise BackupError(f"Bản khôi phục không khớp {MANIFEST}: {shown}{more}")
    chosen = snapshot_id or store.list()[-1].snapshot_id
    return RestoreResult(chosen, count, to)
