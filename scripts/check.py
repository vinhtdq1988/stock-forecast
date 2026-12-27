"""Kiểm tra dự án: `uv run python scripts/check.py [phần ...]`.

Không ghi phần nào thì chạy đủ mọi phần; máy cá nhân và CI dùng chung lệnh này. Ghi tên phần thì chỉ
chạy phần đó, ví dụ `check.py lint unit`. Bước nào lỗi thì dừng ngay tại đó.

Mỗi phần test lưu số đo độ phủ riêng. Phần `coverage` gộp lại rồi so với ngưỡng, và từ chối khi có
phần chưa đạt hoặc đã chạy trước lần sửa code gần nhất.
"""

import argparse
import io
import os
import subprocess
import sys
import time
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
# Test integration chạy lâu nhất nên được chia đều theo số file.
INTEGRATION_PARTS = 4


def _test_parts() -> dict[str, tuple[str, ...]]:
    """Đường dẫn test của từng phần chạy song song. File mới tự vào một phần."""
    slow = sorted(
        path.relative_to(ROOT).as_posix()
        for path in (ROOT / "tests" / "integration").rglob("test_*.py")
    )
    slow = [path for path in slow if path not in SPEED_TESTS]
    return {
        "unit": ("tests/unit",),
        "contract": ("tests/contract", "tests/golden", "tests/lookahead"),
        **{
            f"integration-{number + 1}": tuple(slow[number::INTEGRATION_PARTS])
            for number in range(INTEGRATION_PARTS)
        },
    }


TEST_PARTS = _test_parts()
PARTS = ("lint", *TEST_PARTS, "coverage", "speed")


def coverage_file(part: str) -> Path:
    return ROOT / f".coverage.{part}"


def steps(part: str) -> tuple[tuple[str, ...], ...]:
    """Các lệnh của một phần, theo thứ tự chạy."""
    if part == "lint":
        return (("ruff", "format", "--check", "."), ("ruff", "check", "."), ("mypy",))
    if part == "speed":
        # Chạy một mình: không chia tiến trình, không đo độ phủ.
        return (("pytest", *SPEED_TESTS),)
    if part == "coverage":
        files = [str(coverage_file(name)) for name in TEST_PARTS]
        return (("coverage", "combine", "--keep", *files), ("coverage", "report"))
    # `-n auto`: chia test cho nhiều tiến trình (pytest-xdist).
    # `--dist loadscope`: test cùng file ở cùng một tiến trình, nên fixture `scope="module"` chỉ
    # dựng một lần.
    # Một phần không thể đạt ngưỡng độ phủ, nên ngưỡng chỉ xét ở phần `coverage`.
    return (
        (
            *("pytest", "-n", "auto", "--dist", "loadscope"),
            *("--cov", "--cov-report=", "--cov-fail-under=0"),
            *TEST_PARTS[part],
        ),
    )


def outdated_parts() -> list[str]:
    """Các phần test chưa đạt, hoặc đạt trước lần sửa code gần nhất."""
    sources = [ROOT / "pyproject.toml", ROOT / "uv.lock"]
    for folder in ("src", "tests", "config"):
        sources += [
            path
            for path in (ROOT / folder).rglob("*")
            if path.is_file() and "__pycache__" not in path.parts
        ]
    changed = max(path.stat().st_mtime for path in sources)
    return [
        name
        for name in TEST_PARTS
        if not coverage_file(name).is_file() or coverage_file(name).stat().st_mtime < changed
    ]


def run_command(command: Sequence[str], data_file: Path | None = None) -> int:
    """Chạy một lệnh ở thư mục gốc và trả về mã thoát; `data_file` là nơi lưu số đo độ phủ."""
    env = None if data_file is None else {**os.environ, "COVERAGE_FILE": str(data_file)}
    return subprocess.run(command, cwd=ROOT, check=False, env=env).returncode


def run_part(part: str) -> int:
    """Chạy một phần. Phần test không đạt thì xóa số đo của nó, để không bị gộp nhầm."""
    data_file = coverage_file(part) if part in TEST_PARTS else None
    if data_file is not None:
        data_file.unlink(missing_ok=True)
    if part == "coverage" and (outdated := outdated_parts()):
        print(f"Cần chạy lại trước khi gộp độ phủ: {' '.join(outdated)}", file=sys.stderr)
        return 1
    for step in steps(part):
        print(f"==> [{part}] {' '.join(step[:6])}", flush=True)
        exit_code = run_command([sys.executable, "-m", *step], data_file)
        if exit_code != 0:
            if data_file is not None:
                data_file.unlink(missing_ok=True)
            return exit_code
    return 0


def main(arguments: Sequence[str] = ()) -> int:
    """Chạy lần lượt các phần. Trả 0 khi mọi phần đạt, ngược lại trả mã của phần lỗi."""
    parser = argparse.ArgumentParser(description="Kiểm tra dự án; không ghi phần nào thì chạy đủ.")
    parser.add_argument("parts", nargs="*", metavar="phần", help=", ".join(PARTS))
    chosen = parser.parse_args(arguments).parts
    if unknown := sorted(set(chosen) - set(PARTS)):
        parser.error(f"không có phần {', '.join(unknown)}; các phần: {', '.join(PARTS)}")
    for part in [name for name in PARTS if not chosen or name in chosen]:
        started = time.monotonic()
        exit_code = run_part(part)
        minutes = (time.monotonic() - started) / 60
        if exit_code != 0:
            print(f"Lỗi ở phần {part} sau {minutes:.1f} phút (mã {exit_code})", file=sys.stderr)
            return exit_code
        print(f"Đạt phần {part}: {minutes:.1f} phút", flush=True)
    return 0


if __name__ == "__main__":
    # Console Windows mặc định không phải UTF-8, nên chữ tiếng Việt sẽ bị lỗi.
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):
            stream.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
