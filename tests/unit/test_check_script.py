"""Kiểm tra cách chia phần, thứ tự chạy và mã thoát của `scripts/check.py`."""

import importlib.util
import os
from collections.abc import Sequence
from pathlib import Path
from types import ModuleType

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "check.py"
ROOT = SCRIPT.parents[1]
TESTS = ["unit", "contract", "integration-1", "integration-2", "integration-3", "integration-4"]
ORDER = ["lint", *TESTS, "coverage", "speed"]


class FakeRunner:
    """Thay phần gọi lệnh: ghi lại lệnh, tạo file độ phủ, trả mã lỗi ở lệnh được chọn."""

    def __init__(self, failing: str | None = None) -> None:
        self.failing = failing
        self.commands: list[str] = []

    def __call__(self, command: Sequence[str], data_file: Path | None = None) -> int:
        text = " ".join(command[2:])
        self.commands.append(text)
        if data_file is not None:
            data_file.touch()
        return 3 if self.failing is not None and text.startswith(self.failing) else 0


@pytest.fixture
def check(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    """Script thật, nhưng làm việc trên một dự án rỗng để không chạm vào số đo độ phủ thật."""
    spec = importlib.util.spec_from_file_location("check_script", SCRIPT)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    for name in ("pyproject.toml", "uv.lock", "src/code.py"):
        path = tmp_path / name
        path.parent.mkdir(exist_ok=True)
        path.touch()
        os.utime(path, (1_000, 1_000))
    monkeypatch.setattr(module, "ROOT", tmp_path)
    return module


@pytest.fixture
def runner(check: ModuleType, monkeypatch: pytest.MonkeyPatch) -> FakeRunner:
    fake = FakeRunner()
    monkeypatch.setattr(check, "run_command", fake)
    return fake


def test_without_arguments_every_part_runs_in_order(check: ModuleType, runner: FakeRunner) -> None:
    assert list(check.PARTS) == ORDER

    assert check.main() == 0

    assert runner.commands == [" ".join(step) for part in ORDER for step in check.steps(part)]


def test_only_the_chosen_parts_run(check: ModuleType, runner: FakeRunner) -> None:
    assert check.main(["unit", "lint"]) == 0

    assert runner.commands == [
        "ruff format --check .",
        "ruff check .",
        "mypy",
        " ".join(check.steps("unit")[0]),
    ]


def test_an_unknown_part_is_refused(check: ModuleType, runner: FakeRunner) -> None:
    with pytest.raises(SystemExit) as error:
        check.main(["units"])

    assert error.value.code == 2
    assert runner.commands == []


@pytest.mark.parametrize(
    ("failing", "count"),
    [("ruff format", 1), ("ruff check", 2), ("mypy", 3), ("pytest", 4), ("coverage report", 11)],
)
def test_stops_at_the_first_failing_step(
    check: ModuleType, runner: FakeRunner, failing: str, count: int
) -> None:
    runner.failing = failing

    assert check.main() == 3
    assert len(runner.commands) == count


def test_every_test_file_is_in_exactly_one_part(check: ModuleType) -> None:
    paths = [path for name in TESTS for path in check.TEST_PARTS[name]] + list(check.SPEED_TESTS)
    files = [path.relative_to(ROOT).as_posix() for path in (ROOT / "tests").rglob("test_*.py")]

    for file in files:
        assert sum(file == path or file.startswith(f"{path}/") for path in paths) == 1, file


def test_every_performance_file_runs_alone(check: ModuleType) -> None:
    """Thêm file đo thời gian mới mà quên khai báo thì test này báo lỗi."""
    found = sorted(
        path.relative_to(ROOT).as_posix() for path in ROOT.glob("tests/**/test_*_performance.py")
    )

    assert sorted(check.SPEED_TESTS) == found
    assert check.steps("speed") == (("pytest", *check.SPEED_TESTS),)


@pytest.mark.parametrize("part", TESTS)
def test_parallel_parts_keep_each_file_in_one_process(check: ModuleType, part: str) -> None:
    [step] = check.steps(part)

    assert step[step.index("--dist") + 1] == "loadscope"


# --- gộp độ phủ -----------------------------------------------------------------------------------


def test_coverage_needs_every_test_part(
    check: ModuleType, runner: FakeRunner, capsys: pytest.CaptureFixture[str]
) -> None:
    assert check.main(["unit", "coverage"]) == 1

    assert not any(command.startswith("coverage") for command in runner.commands)
    assert " ".join(TESTS[1:]) in capsys.readouterr().err


def test_coverage_refuses_parts_older_than_the_code(check: ModuleType, runner: FakeRunner) -> None:
    assert check.main(TESTS) == 0
    assert check.outdated_parts() == []

    old = check.coverage_file("contract")
    os.utime(old, (500, 500))

    assert check.outdated_parts() == ["contract"]
    assert check.main(["coverage"]) == 1


def test_a_failed_part_leaves_no_coverage_data(check: ModuleType, runner: FakeRunner) -> None:
    assert check.main(["unit"]) == 0
    runner.failing = "pytest"

    assert check.main(["unit"]) == 3

    assert not check.coverage_file("unit").exists()
