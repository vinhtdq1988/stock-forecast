"""Khóa chạy bằng file, dùng được trên Windows và Linux (F9.01).

File khóa chứa mã tiến trình đang giữ. Tiến trình đã chết thì khóa của nó bị thay.
"""

import os
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from stock_analysis.core.errors import LockedError

_ACCESS_DENIED = 5
_STILL_ACTIVE = 259
_QUERY_LIMITED_INFORMATION = 0x1000


def process_exists(pid: int) -> bool:
    """Tiến trình `pid` còn chạy không."""
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.OpenProcess.restype = wintypes.HANDLE
        handle = kernel32.OpenProcess(_QUERY_LIMITED_INFORMATION, False, pid)
        if not handle:
            # Không đủ quyền hỏi nghĩa là tiến trình có tồn tại.
            return bool(ctypes.get_last_error() == _ACCESS_DENIED)
        try:
            code = wintypes.DWORD()
            ok = kernel32.GetExitCodeProcess(handle, ctypes.byref(code))
            return bool(ok) and code.value == _STILL_ACTIVE
        finally:
            kernel32.CloseHandle(handle)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


class FileRunLock:
    """Khóa bằng file để mỗi lúc chỉ có một lần chạy tự động."""

    def __init__(self, path: Path) -> None:
        self._path = path

    @contextmanager
    def hold(self) -> Iterator[None]:
        self._acquire()
        try:
            yield
        finally:
            self._release()

    def _acquire(self) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        for _ in range(2):
            try:
                descriptor = os.open(self._path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            except FileExistsError:
                self._take_over_if_stale()
                continue
            with os.fdopen(descriptor, "w", encoding="utf-8") as file:
                file.write(str(os.getpid()))
            return
        raise LockedError(f"Việc này đang bị khóa bởi lần chạy khác ({self._path})")

    def _take_over_if_stale(self) -> None:
        """Xóa file khóa của tiến trình đã chết; khóa còn sống thì báo lỗi."""
        holder = self._holder()
        if holder is not None and process_exists(holder):
            raise LockedError(
                f"Việc này đang bị khóa bởi tiến trình {holder}: một lần chạy khác đang làm. "
                "Thử lại khi nó xong"
            )
        # Lần chạy khác có thể vừa xóa; vòng sau thử lại.
        self._path.unlink(missing_ok=True)

    def _holder(self) -> int | None:
        try:
            return int(self._path.read_text(encoding="utf-8").strip())
        except (OSError, ValueError):
            return None

    def _release(self) -> None:
        # Chỉ xóa khóa của chính mình.
        if self._holder() == os.getpid():
            self._path.unlink(missing_ok=True)
