"""Đo tài nguyên máy: tỉ lệ đĩa đã dùng của ổ chứa thư mục dữ liệu (F10.03)."""

import shutil
from collections.abc import Callable
from pathlib import Path

# Giống `shutil.disk_usage`: (tổng, đã dùng, còn trống).
DiskUsage = Callable[[Path], tuple[int, int, int]]


class SystemDiskProbe:
    """Cài `DiskProbe` bằng `shutil.disk_usage`; `usage` tiêm vào được để test không đo đĩa thật."""

    def __init__(self, path: Path, usage: DiskUsage = shutil.disk_usage) -> None:
        self._path = path
        self._usage = usage

    def used_percent(self) -> float:
        """Phần trăm đĩa đã dùng (0–100). Thư mục chưa có thì đo ở thư mục cha gần nhất."""
        total, _, free = self._usage(self._existing(self._path))
        if total <= 0:
            raise OSError(f"Không đọc được dung lượng đĩa chứa {self._path}")
        return (total - free) / total * 100

    @staticmethod
    def _existing(path: Path) -> Path:
        while not path.exists() and path != path.parent:
            path = path.parent
        return path
