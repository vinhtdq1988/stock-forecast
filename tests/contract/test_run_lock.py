"""Khóa chạy: hai lần chạy không đồng thời, khóa của tiến trình đã chết được giải phóng."""

import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

import pytest

from stock_analysis.adapters.storage.run_lock import FileRunLock
from stock_analysis.core.errors import LockedError
from stock_analysis.core.ports import RunLock

# Thêm bản cài đặt mới ở đây khi có, ví dụ khóa trong PostgreSQL ở Phase 2.
LockFactory = Callable[[Path], RunLock]
BACKENDS: dict[str, LockFactory] = {"file": FileRunLock}


@pytest.fixture(params=sorted(BACKENDS))
def make(request: pytest.FixtureRequest, tmp_path: Path) -> Callable[[], RunLock]:
    factory = BACKENDS[request.param]
    return lambda: factory(tmp_path / "run.lock")


def test_a_second_run_is_refused_while_the_first_holds_the_lock(
    make: Callable[[], RunLock],
) -> None:
    with make().hold(), pytest.raises(LockedError, match="đang bị khóa"), make().hold():
        pytest.fail("không được vào khối này")


def test_the_lock_is_free_again_after_the_first_run_ends(make: Callable[[], RunLock]) -> None:
    with make().hold():
        pass

    with make().hold():
        pass


def test_the_lock_is_released_when_the_run_fails(make: Callable[[], RunLock]) -> None:
    with pytest.raises(RuntimeError), make().hold():
        raise RuntimeError("lỗi giữa chừng")

    with make().hold():
        pass


def test_the_lock_of_a_dead_process_is_released(tmp_path: Path) -> None:
    finished = subprocess.run([sys.executable, "-c", "pass"], check=True)
    path = tmp_path / "run.lock"
    path.write_text(str(_dead_pid()), encoding="utf-8")
    assert finished.returncode == 0

    with FileRunLock(path).hold():
        assert path.read_text(encoding="utf-8").strip() != str(_dead_pid())


def test_a_lock_file_with_nothing_readable_is_taken_over(tmp_path: Path) -> None:
    path = tmp_path / "run.lock"
    path.write_text("không phải số", encoding="utf-8")

    with FileRunLock(path).hold():
        pass


def test_the_lock_of_a_live_process_is_respected(tmp_path: Path) -> None:
    path = tmp_path / "run.lock"
    child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
    try:
        path.write_text(str(child.pid), encoding="utf-8")

        with pytest.raises(LockedError), FileRunLock(path).hold():
            pytest.fail("không được vào khối này")
    finally:
        child.kill()
        child.wait()


def _dead_pid() -> int:
    """Mã của một tiến trình đã kết thúc."""
    child = subprocess.Popen([sys.executable, "-c", "pass"])
    child.wait()
    return child.pid
