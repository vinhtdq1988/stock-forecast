"""Kho sao lưu giả: mỗi lần sao lưu là một thư mục chép nguyên, dùng chung cho các test sao lưu."""

import shutil
from collections.abc import Callable, Sequence
from datetime import datetime
from pathlib import Path
from typing import Any

from stock_analysis.core.errors import BackupError
from stock_analysis.core.ports import SnapshotInfo


class DirectoryBackupStore:
    """Cài `BackupStore` bằng cách chép thư mục vào `root/snap-NNN`.

    `calls` ghi lại từng lệnh theo thứ tự. Đặt tên lệnh vào `fail_on` để lệnh đó báo
    `BackupError`, giả lập kho hỏng hoặc hết dung lượng.
    """

    def __init__(self, root: Path, *, now: Callable[[], datetime]) -> None:
        self.root = root
        self._now = now
        self.calls: list[tuple[str, dict[str, Any]]] = []
        self.fail_on: set[str] = set()
        self.last_staged: Path | None = None
        self._snapshots: dict[str, SnapshotInfo] = {}

    def snapshot_dir(self, snapshot_id: str) -> Path:
        """Thư mục chứa nội dung của một snapshot."""
        return self.root / snapshot_id

    def backup(self, directory: Path) -> SnapshotInfo:
        self._call("backup", directory=directory)
        self.last_staged = directory
        snapshot_id = f"snap-{len(self._snapshots) + 1:03d}"
        shutil.copytree(directory, self.snapshot_dir(snapshot_id))
        info = SnapshotInfo(snapshot_id=snapshot_id, created_at=self._now())
        self._snapshots[snapshot_id] = info
        return info

    def restore(self, snapshot_id: str | None, to: Path) -> None:
        self._call("restore", snapshot_id=snapshot_id, to=to)
        found = self._find(snapshot_id)
        shutil.copytree(self.snapshot_dir(found.snapshot_id), to, dirs_exist_ok=True)

    def forget(self, *, keep_daily: int, keep_weekly: int, keep_monthly: int) -> None:
        self._call(
            "forget", keep_daily=keep_daily, keep_weekly=keep_weekly, keep_monthly=keep_monthly
        )

    def check(self) -> None:
        self._call("check")

    def list(self) -> Sequence[SnapshotInfo]:
        self._call("list")
        return tuple(self._snapshots.values())

    def names(self) -> tuple[str, ...]:
        """Tên các lệnh đã gọi, theo thứ tự."""
        return tuple(name for name, _ in self.calls)

    def _call(self, name: str, **arguments: Any) -> None:
        self.calls.append((name, arguments))
        if name in self.fail_on:
            raise BackupError(f"Kho giả báo lỗi ở lệnh {name}")

    def _find(self, snapshot_id: str | None) -> SnapshotInfo:
        if not self._snapshots:
            raise BackupError("Kho chưa có snapshot nào")
        if snapshot_id is None:
            return tuple(self._snapshots.values())[-1]
        if snapshot_id not in self._snapshots:
            raise BackupError(f"Không có snapshot {snapshot_id}")
        return self._snapshots[snapshot_id]
