"""`BackupStore` dùng công cụ `restic`: kho mã hóa, chống trùng, có chính sách giữ bản.

Địa chỉ kho và mật khẩu chỉ đi qua biến môi trường `RESTIC_REPOSITORY` / `RESTIC_PASSWORD` của
tiến trình con, không bao giờ nằm trong dòng lệnh. Mọi thông báo lỗi đều được lược bỏ hai giá trị
này trước khi đưa ra ngoài.

Lệnh `restic` chạy qua một `Runner` được tiêm vào, nên test không cần cài `restic`.
"""

import json
import os
import re
import subprocess
from collections.abc import Callable, Mapping, Sequence
from datetime import datetime
from pathlib import Path
from typing import Any

from stock_analysis.core.errors import BackupError
from stock_analysis.core.ports import SnapshotInfo

Runner = Callable[[Sequence[str], Mapping[str, str]], "subprocess.CompletedProcess[str]"]

REPOSITORY_VARIABLE = "RESTIC_REPOSITORY"
PASSWORD_VARIABLE = "RESTIC_PASSWORD"
BACKUP_VARIABLES = (REPOSITORY_VARIABLE, PASSWORD_VARIABLE)
# Mỗi lệnh restic chạy tối đa bằng này, để một kho treo không giữ cả hệ thống.
TIMEOUT_SECONDS = 3 * 60 * 60
# Số ký tự cuối của mỗi luồng đầu ra được giữ lại trong thông báo lỗi.
TAIL_CHARS = 1_000
REDACTED = "***"
_FRACTION = re.compile(r"(\.\d{6})\d+")


def subprocess_runner(
    argv: Sequence[str], env: Mapping[str, str]
) -> "subprocess.CompletedProcess[str]":
    """Chạy lệnh thật. `env` được thêm vào môi trường hiện tại (cần `PATH`, `HOME`...)."""
    return subprocess.run(
        list(argv),
        env={**os.environ, **env},
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=TIMEOUT_SECONDS,
        check=False,
    )


def _parse_time(text: str) -> datetime:
    """Đọc thời điểm của restic (có thể có 9 chữ số phần giây, hậu tố `Z`)."""
    cleaned = _FRACTION.sub(r"\1", text)
    if cleaned.endswith("Z"):
        cleaned = cleaned[:-1] + "+00:00"
    return datetime.fromisoformat(cleaned)


class ResticBackupStore:
    """Sao lưu qua `restic`. `repository` và `password` lấy từ môi trường ở nơi lắp ráp."""

    def __init__(self, *, run: Runner, repository: str, password: str) -> None:
        self._run = run
        self._repository = repository
        self._password = password

    # --- BackupStore ---------------------------------------------------------------------------

    def backup(self, directory: Path) -> SnapshotInfo:
        """Sao lưu `directory`; trả snapshot vừa tạo."""
        output = self._call("backup", "--json", str(directory))
        snapshot_id = _summary_snapshot_id(output)
        if snapshot_id is None:
            raise BackupError("restic backup không báo mã snapshot trong kết quả")
        for info in self.list():
            if info.snapshot_id == snapshot_id:
                return info
        raise BackupError(f"Không thấy snapshot {snapshot_id} trong kho sau khi sao lưu")

    def list(self) -> Sequence[SnapshotInfo]:
        """Các snapshot, cũ nhất trước."""
        return tuple(
            SnapshotInfo(snapshot_id=entry["short_id"], created_at=_parse_time(entry["time"]))
            for entry in self._snapshots()
        )

    def restore(self, snapshot_id: str | None, to: Path) -> None:
        """Lấy nội dung snapshot (mặc định: mới nhất) về `to`.

        Dùng cú pháp `<id>:<thư mục tạm>` để `to` chứa thẳng nội dung, không kèm đường dẫn
        tuyệt đối của thư mục tạm lúc sao lưu.
        """
        snapshots = self._snapshots()
        if not snapshots:
            raise BackupError("Kho chưa có snapshot nào để khôi phục")
        entry = snapshots[-1] if snapshot_id is None else _find(snapshots, snapshot_id)
        paths = entry.get("paths") or []
        if not paths:
            raise BackupError(f"Snapshot {entry['short_id']} không ghi đường dẫn gốc")
        self._call("restore", f"{entry['short_id']}:{paths[0]}", "--target", str(to))

    def forget(self, *, keep_daily: int, keep_weekly: int, keep_monthly: int) -> None:
        """Giữ ngần ấy bản theo ngày/tuần/tháng, xóa phần còn lại và dọn kho."""
        self._call(
            "forget",
            "--keep-daily",
            str(keep_daily),
            "--keep-weekly",
            str(keep_weekly),
            "--keep-monthly",
            str(keep_monthly),
            "--prune",
        )

    def check(self) -> None:
        """Kiểm tra tính toàn vẹn của kho."""
        self._call("check")

    # --- nội bộ --------------------------------------------------------------------------------

    def _snapshots(self) -> Sequence[dict[str, Any]]:
        output = self._call("snapshots", "--json")
        try:
            entries = json.loads(output or "[]")
        except ValueError as error:
            raise BackupError("restic snapshots trả kết quả không phải JSON") from error
        if not isinstance(entries, list):
            raise BackupError("restic snapshots trả kết quả không phải danh sách")
        return sorted(entries, key=lambda entry: _parse_time(entry["time"]))

    def _call(self, command: str, *arguments: str) -> str:
        argv = ["restic", command, *arguments]
        env = {REPOSITORY_VARIABLE: self._repository, PASSWORD_VARIABLE: self._password}
        try:
            done = self._run(argv, env)
        except FileNotFoundError as error:
            raise BackupError(
                "Không chạy được restic: chưa cài hoặc không có trong PATH"
            ) from error
        except subprocess.TimeoutExpired as error:
            raise BackupError(f"restic {command} quá {TIMEOUT_SECONDS} giây, đã dừng") from error
        if done.returncode != 0:
            detail = " | ".join(
                part for part in (self._scrub(done.stderr), self._scrub(done.stdout)) if part
            )
            raise BackupError(f"restic {command} lỗi (mã {done.returncode}): {detail}")
        return done.stdout or ""

    def _scrub(self, text: str | None) -> str:
        """Bỏ địa chỉ kho và mật khẩu khỏi `text`, rồi giữ phần đuôi."""
        cleaned = text or ""
        for secret in (self._password, self._repository):
            if secret:
                cleaned = cleaned.replace(secret, REDACTED)
        return cleaned.strip()[-TAIL_CHARS:]


def _summary_snapshot_id(output: str) -> str | None:
    """Mã snapshot trong dòng `summary` của `restic backup --json`."""
    found = None
    for line in output.splitlines():
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if isinstance(entry, dict) and entry.get("message_type") == "summary":
            found = entry.get("snapshot_id") or found
    return str(found) if found else None


def _find(snapshots: Sequence[dict[str, Any]], snapshot_id: str) -> dict[str, Any]:
    for entry in snapshots:
        if snapshot_id in (entry["short_id"], entry["id"]):
            return entry
    raise BackupError(f"Không có snapshot {snapshot_id} trong kho")
