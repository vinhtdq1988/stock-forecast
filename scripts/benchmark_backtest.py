"""Đo thời gian và bộ nhớ lớn nhất của backtest mặc định (SC-005).

    uv run python scripts/benchmark_backtest.py --workers 2

Chạy `sa backtest` với thí nghiệm `exploration` trên dữ liệu 2015 đến hết 2024 (đúng 10 năm,
không chạm cửa sổ khóa). Bộ nhớ là tổng của mọi tiến trình. Vượt 15 phút hoặc 4 GB, hoặc
backtest hỏng, thì trả mã khác 0. Cần đăng ký ngưỡng trước (`sa experiment new`).
"""

import argparse
import io
import os
import subprocess
import sys
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

import psutil

ROOT = Path(__file__).resolve().parents[1]
TIME_LIMIT_SECONDS = 15 * 60
MEMORY_LIMIT_BYTES = 4 * 1024**3
# Cửa sổ đầu tiên đến cửa sổ cuối cùng trước mốc khóa; dữ liệu học bắt đầu từ 2015.
FIRST_DAY, LAST_DAY = "2017-01-01", "2024-12-31"
# Mã thoát của `sa backtest` vẫn cho một số đo dùng được: thành công, hoặc thiếu vài mã.
_MEASURED = (0, 1)


@dataclass(frozen=True)
class Measurement:
    seconds: float
    peak_bytes: int
    exit_code: int


def command(config: str | None = None) -> list[str]:
    """Lệnh backtest được đo. Không bao giờ mở cửa sổ khóa."""
    found = [
        sys.executable,
        "-c",
        "from stock_analysis.cli.app import app; app()",
        "backtest",
        "--experiment",
        "exploration",
        "--from",
        FIRST_DAY,
        "--to",
        LAST_DAY,
    ]
    return found if config is None else [*found, "--config", config]


def _memory(process: psutil.Process) -> int:
    """Tổng bộ nhớ thường trú của tiến trình và mọi tiến trình con cháu."""
    total = 0
    try:
        members = [process, *process.children(recursive=True)]
    except psutil.NoSuchProcess:
        return 0
    for member in members:
        try:
            total += member.memory_info().rss
        except psutil.NoSuchProcess:  # tiến trình vừa kết thúc
            continue
    return total


def measure(arguments: Sequence[str], *, workers: int, interval: float = 0.2) -> Measurement:
    """Chạy lệnh với `workers` tiến trình và đo đến khi nó kết thúc."""
    environment = {**os.environ, "SA_BACKTEST__WORKERS": str(workers)}
    started = time.monotonic()
    child = subprocess.Popen(list(arguments), cwd=ROOT, env=environment)
    peak = 0
    try:
        process = psutil.Process(child.pid)
        while child.poll() is None:
            peak = max(peak, _memory(process))
            time.sleep(interval)
    except psutil.NoSuchProcess:
        pass
    finally:
        exit_code = child.wait()
    return Measurement(time.monotonic() - started, peak, exit_code)


def _verdict(within: bool) -> str:
    return "đạt" if within else "VƯỢT"


def main(argv: Sequence[str] | None = None, *, run: Callable[..., Measurement] = measure) -> int:
    parser = argparse.ArgumentParser(description="Đo backtest mặc định so với 15 phút và 4 GB.")
    parser.add_argument("--workers", type=int, default=2, help="Số tiến trình của backtest.")
    parser.add_argument("--config", help="File cấu hình ghi đè, như `sa --config`.")
    options = parser.parse_args(argv)

    found = run(command(options.config), workers=options.workers)

    fast = found.seconds <= TIME_LIMIT_SECONDS
    small = found.peak_bytes <= MEMORY_LIMIT_BYTES
    completed = found.exit_code in _MEASURED
    print(f"Số tiến trình: {options.workers}")
    print(f"Thời gian: {found.seconds / 60:.1f} phút; mốc 15 phút: {_verdict(fast)}")
    print(f"Bộ nhớ lớn nhất: {found.peak_bytes / 1024**3:.2f} GB; mốc 4 GB: {_verdict(small)}")
    if not completed:
        print(f"Backtest không hoàn tất (mã thoát {found.exit_code}); số đo không dùng được.")
    return 0 if fast and small and completed else 1


if __name__ == "__main__":
    # Console Windows mặc định không phải UTF-8, nên chữ tiếng Việt sẽ bị lỗi.
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):
            stream.reconfigure(encoding="utf-8")
    sys.exit(main())
