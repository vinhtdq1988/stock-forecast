"""Kiểm tra thứ tự chạy và mã thoát của `scripts/check.py`."""

import importlib.util
from collections.abc import Sequence
from pathlib import Path
from types import ModuleType

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "check.py"
EXPECTED_ORDER = ["ruff format", "ruff check", "mypy", "pytest -n", "pytest tests"]


def step_name(command: Sequence[str]) -> str:
    """Rút tên bước từ lệnh thật, ví dụ `[python, -m, ruff, check, .]` thành `ruff check`."""
    text = " ".join(command[1:])
    matches = [name for name in EXPECTED_ORDER if f"-m {name}" in text]
    assert len(matches) == 1, f"không nhận ra lệnh: {text}"
    return matches[0]


class FakeRunner:
    """Thay phần gọi lệnh: ghi lại các bước, trả mã lỗi ở bước được chọn."""

    def __init__(self, failing_step: str | None = None, exit_code: int = 1) -> None:
        self.failing_step = failing_step
        self.exit_code = exit_code
        self.steps: list[str] = []

    def __call__(self, command: Sequence[str]) -> int:
        name = step_name(command)
        self.steps.append(name)
        return self.exit_code if name == self.failing_step else 0


@pytest.fixture
def check() -> ModuleType:
    spec = importlib.util.spec_from_file_location("check_script", SCRIPT)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_runs_every_step_in_order_and_returns_zero(
    check: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    runner = FakeRunner()
    monkeypatch.setattr(check, "run_command", runner)

    assert check.main() == 0
    assert runner.steps == EXPECTED_ORDER


@pytest.mark.parametrize("position", range(len(EXPECTED_ORDER)))
def test_stops_at_first_failing_step(
    check: ModuleType, monkeypatch: pytest.MonkeyPatch, position: int
) -> None:
    runner = FakeRunner(failing_step=EXPECTED_ORDER[position], exit_code=3)
    monkeypatch.setattr(check, "run_command", runner)

    assert check.main() != 0
    assert runner.steps == EXPECTED_ORDER[: position + 1]


def test_speed_tests_run_alone_and_none_is_skipped(check: ModuleType) -> None:
    """File bị loại khỏi lượt song song phải đúng là file chạy riêng ở bước cuối."""
    parallel, alone = check.STEPS[-2:]
    ignored = [part.removeprefix("--ignore=") for part in parallel if part.startswith("--ignore")]

    assert alone == ("pytest", *ignored)
    assert all((SCRIPT.parents[1] / path).is_file() for path in ignored)


def test_every_performance_file_runs_alone(check: ModuleType) -> None:
    """Thêm file đo thời gian mới mà quên khai báo thì test này báo lỗi."""
    root = SCRIPT.parents[1]
    found = sorted(
        path.relative_to(root).as_posix() for path in root.glob("tests/**/test_*_performance.py")
    )

    assert sorted(check.SPEED_TESTS) == found


def test_parallel_step_keeps_each_file_in_one_process(check: ModuleType) -> None:
    parallel = check.STEPS[-2]

    assert parallel[parallel.index("--dist") + 1] == "loadscope"
