"""Chạy mọi bước kiểm tra của dự án: `uv run python scripts/check.py`.

Máy cá nhân và CI dùng chung lệnh này. Bước nào lỗi thì dừng ngay tại đó.
"""

import io
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# Các file đo thời gian chạy. Chạy chung với test khác thì máy bận và số đo sai.
SPEED_TESTS = (
    "tests/integration/test_challenger_performance.py",
    "tests/integration/test_evaluate_performance.py",
    "tests/integration/test_learning_performance.py",
    "tests/integration/test_web_performance.py",
)

STEPS: tuple[tuple[str, ...], ...] = (
    ("ruff", "format", "--check", "."),
    ("ruff", "check", "."),
    ("mypy",),
    # `-n auto`: chia test cho nhiều tiến trình (pytest-xdist), vì bộ test integration chạy rất lâu.
    # `--dist loadscope`: test cùng file ở cùng một tiến trình, nên fixture `scope="module"` chỉ
    # dựng một lần.
    (
        *("pytest", "-n", "auto", "--dist", "loadscope", "--cov"),
        *(f"--ignore={path}" for path in SPEED_TESTS),
    ),
    # Chạy một mình sau cùng: không chia tiến trình, không đo độ phủ.
    ("pytest", *SPEED_TESTS),
)


def run_command(command: Sequence[str]) -> int:
    """Chạy một lệnh ở thư mục gốc của dự án và trả về mã thoát."""
    return subprocess.run(command, cwd=ROOT, check=False).returncode


def main() -> int:
    """Chạy lần lượt các bước. Trả 0 khi mọi bước đạt, ngược lại trả mã của bước lỗi."""
    for step in STEPS:
        print(f"==> {' '.join(step)}", flush=True)
        exit_code = run_command([sys.executable, "-m", *step])
        if exit_code != 0:
            print(f"Lỗi ở bước: {' '.join(step)} (mã thoát {exit_code})", file=sys.stderr)
            return exit_code
    return 0


if __name__ == "__main__":
    # Console Windows mặc định không phải UTF-8, nên chữ tiếng Việt sẽ bị lỗi.
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):
            stream.reconfigure(encoding="utf-8")
    sys.exit(main())
