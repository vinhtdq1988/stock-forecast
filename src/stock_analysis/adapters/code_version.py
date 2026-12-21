"""Phiên bản mã nguồn đang chạy: git commit và cờ “có thay đổi chưa commit” (F2.03)."""

import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

from stock_analysis.core.errors import StockAnalysisError

_TIMEOUT_SECONDS = 30


@dataclass(frozen=True)
class CodeVersion:
    """Phiên bản code đang chạy: git commit và cờ có thay đổi chưa commit."""

    commit: str
    dirty: bool


def _git(directory: Path, *args: str) -> str:
    program = shutil.which("git")
    if program is None:
        raise StockAnalysisError(
            "Không tìm thấy chương trình git, nên không ghi được phiên bản mã nguồn của dự báo"
        )
    done = subprocess.run(
        [program, *args],
        cwd=directory,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
        timeout=_TIMEOUT_SECONDS,
    )
    if done.returncode != 0:
        detail = done.stderr.strip() or f"mã thoát {done.returncode}"
        raise StockAnalysisError(
            f"Không đọc được phiên bản git của {directory} ({detail}). "
            "Hãy chạy từ thư mục dự án đã có git và ít nhất một commit"
        )
    return done.stdout.strip()


def read_code_version(directory: Path) -> CodeVersion:
    """Commit hiện tại của kho git chứa `directory`.

    Không có git hoặc không phải kho git thì báo lỗi.
    """
    commit = _git(directory, "rev-parse", "HEAD")
    changes = _git(directory, "status", "--porcelain")
    return CodeVersion(commit=commit, dirty=bool(changes))
