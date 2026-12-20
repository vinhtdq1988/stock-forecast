"""`scripts/benchmark_backtest.py`: đo thời gian và bộ nhớ của backtest mặc định (SC-005)."""

import importlib.util
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "benchmark_backtest.py"
GB = 1024**3
# Backtest giả: tiến trình cha và một tiến trình con, mỗi bên giữ 60 MB.
FAKE = """
import subprocess, sys, time
held = bytearray(60 * 1024 * 1024)
child = "import time; held = bytearray(60 * 1024 * 1024); time.sleep(2)"
subprocess.run([sys.executable, "-c", child], check=True)
"""


@pytest.fixture(scope="module")
def benchmark() -> ModuleType:
    spec = importlib.util.spec_from_file_location("benchmark_backtest", SCRIPT)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_memory_is_summed_over_every_process(benchmark: ModuleType) -> None:
    found = benchmark.measure([sys.executable, "-c", FAKE], workers=1, interval=0.05)

    assert found.exit_code == 0
    assert found.peak_bytes > 120 * 1024 * 1024
    assert found.seconds > 1


def test_the_worker_count_reaches_the_backtest(benchmark: ModuleType) -> None:
    code = "import os, sys; sys.exit(int(os.environ['SA_BACKTEST__WORKERS']))"

    assert benchmark.measure([sys.executable, "-c", code], workers=7).exit_code == 7


@pytest.mark.parametrize(
    ("seconds", "gigabytes", "exit_code", "expected"),
    [
        (14 * 60, 3.9, 0, 0),
        (15 * 60, 4.0, 0, 0),
        (15 * 60 + 1, 1.0, 0, 1),
        (60, 4.1, 0, 1),
        # Có mã bị bỏ qua vẫn là một lần đo được; backtest hỏng thì không.
        (60, 1.0, 1, 0),
        (60, 1.0, 2, 1),
        (60, 1.0, 3, 1),
    ],
)
def test_the_result_is_compared_with_both_limits(
    benchmark: ModuleType,
    capsys: pytest.CaptureFixture[str],
    seconds: float,
    gigabytes: float,
    exit_code: int,
    expected: int,
) -> None:
    def fake(command: list[str], *, workers: int) -> Any:
        return benchmark.Measurement(seconds, int(gigabytes * GB), exit_code)

    assert benchmark.main(["--workers", "2"], run=fake) == expected
    printed = capsys.readouterr().out
    assert "15 phút" in printed
    assert "4 GB" in printed


def test_only_exploration_is_run_and_the_holdout_stays_closed(benchmark: ModuleType) -> None:
    seen: list[tuple[list[str], int]] = []

    def fake(command: list[str], *, workers: int) -> Any:
        seen.append((command, workers))
        return benchmark.Measurement(1.0, GB, 0)

    benchmark.main(["--workers", "3", "--config", "khac.yaml"], run=fake)

    [(command, workers)] = seen
    assert workers == 3
    arguments = command[command.index("backtest") :]
    assert arguments == [
        "backtest",
        "--experiment",
        "exploration",
        "--from",
        "2017-01-01",
        "--to",
        "2024-12-31",
        "--config",
        "khac.yaml",
    ]
    assert not {"--open-holdout", "--yes"} & set(command)
