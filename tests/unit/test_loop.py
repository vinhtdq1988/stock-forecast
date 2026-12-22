"""Vòng lặp của `sa run loop`: `sleep` giả, một chu kỳ lỗi không dừng vòng lặp, `SIGTERM` thoát gọn,
nhịp tim được ghi sau mỗi chu kỳ."""

import signal
import threading
from datetime import datetime
from pathlib import Path

import pytest

from stock_analysis.adapters.scheduler.loop import install_stop_handlers, run_loop

NOW = datetime.fromisoformat("2026-12-21T10:00:00+07:00")


class Script:
    """Chu kỳ giả: mỗi lần gọi làm theo bước kế tiếp trong kịch bản. `sleep` giả ghi lại thời gian
    chờ; đủ số chu kỳ thì đặt `stop` như khi nhận `SIGTERM`."""

    def __init__(self, steps: list[float | Exception], stop: threading.Event) -> None:
        self.steps = steps
        self.stop = stop
        self.cycles = 0
        self.sleeps: list[float] = []

    def cycle(self) -> float:
        step = self.steps[self.cycles]
        self.cycles += 1
        if isinstance(step, Exception):
            raise step
        return step

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        if self.cycles >= len(self.steps):
            self.stop.set()


@pytest.fixture
def stop() -> threading.Event:
    return threading.Event()


def loop(
    script: Script, heartbeat: Path, stop: threading.Event, *, once: bool = False
) -> tuple[int, int, str | None]:
    report = run_loop(
        script.cycle,
        heartbeat=heartbeat,
        now=lambda: NOW,
        sleep=script.sleep,
        stop=stop,
        once=once,
        fallback_seconds=600,
    )
    return report.cycles, report.failures, report.last_error


def test_it_runs_a_cycle_then_waits_the_time_the_cycle_asked_for(
    tmp_path: Path, stop: threading.Event
) -> None:
    script = Script([900.0, 300.0], stop)

    cycles, failures, _ = loop(script, tmp_path / "loop.heartbeat", stop)

    assert (cycles, failures) == (2, 0)
    assert script.sleeps == [900.0, 300.0]


def test_a_failing_cycle_is_logged_and_the_loop_goes_on(
    tmp_path: Path, stop: threading.Event, caplog: pytest.LogCaptureFixture
) -> None:
    script = Script([RuntimeError("nguồn sập"), 900.0], stop)

    with caplog.at_level("ERROR"):
        cycles, failures, last_error = loop(script, tmp_path / "loop.heartbeat", stop)

    assert (cycles, failures) == (2, 1)
    assert last_error is not None
    assert "nguồn sập" in last_error
    assert "nguồn sập" in caplog.text
    # Chu kỳ lỗi không nói chờ bao lâu, nên dùng thời gian dự phòng.
    assert script.sleeps == [600, 900.0]


def test_the_heartbeat_is_written_after_every_cycle_even_a_failing_one(
    tmp_path: Path, stop: threading.Event
) -> None:
    heartbeat = tmp_path / "artifacts" / "loop.heartbeat"
    seen: list[bool] = []

    class Watching(Script):
        def sleep(self, seconds: float) -> None:
            seen.append(heartbeat.is_file())
            super().sleep(seconds)

    script = Watching([RuntimeError("lỗi"), 900.0], stop)

    loop(script, heartbeat, stop)

    assert seen == [True, True]
    assert heartbeat.read_text(encoding="utf-8").strip() == NOW.isoformat()


def test_sigterm_during_a_cycle_ends_after_that_cycle_without_waiting(
    tmp_path: Path, stop: threading.Event
) -> None:
    heartbeat = tmp_path / "loop.heartbeat"
    script = Script([900.0, 900.0, 900.0], stop)
    first_cycle = script.cycle

    def cycle_then_signal() -> float:
        wait = first_cycle()
        stop.set()  # như khi nhận SIGTERM giữa chu kỳ
        return wait

    script.cycle = cycle_then_signal  # type: ignore[method-assign]  # thay hành vi trong test

    report = run_loop(
        script.cycle, heartbeat=heartbeat, now=lambda: NOW, sleep=script.sleep, stop=stop
    )

    assert (report.cycles, script.sleeps) == (1, [])
    assert heartbeat.is_file()


def test_sigterm_while_waiting_ends_the_loop_at_once(tmp_path: Path, stop: threading.Event) -> None:
    script = Script([900.0, 900.0], stop)
    waited = script.sleep

    def interrupted(seconds: float) -> None:
        waited(seconds)
        stop.set()

    report = run_loop(
        script.cycle,
        heartbeat=tmp_path / "loop.heartbeat",
        now=lambda: NOW,
        sleep=interrupted,
        stop=stop,
    )

    assert report.cycles == 1


def test_once_runs_exactly_one_cycle_and_never_waits(tmp_path: Path, stop: threading.Event) -> None:
    script = Script([900.0, 900.0], stop)

    cycles, _, _ = loop(script, tmp_path / "loop.heartbeat", stop, once=True)

    assert cycles == 1
    assert script.sleeps == []


def test_once_still_reports_a_failing_cycle(tmp_path: Path, stop: threading.Event) -> None:
    script = Script([RuntimeError("lỗi")], stop)

    _, failures, last_error = loop(script, tmp_path / "loop.heartbeat", stop, once=True)

    assert failures == 1
    assert last_error is not None


def test_an_unwritable_heartbeat_does_not_stop_the_loop(
    tmp_path: Path, stop: threading.Event
) -> None:
    blocker = tmp_path / "blocker"
    blocker.write_text("là file, không phải thư mục", encoding="utf-8")
    script = Script([900.0], stop)

    cycles, failures, _ = loop(script, blocker / "loop.heartbeat", stop)

    assert (cycles, failures) == (1, 0)


# --- tín hiệu thật -----------------------------------------------------------------------------


def test_sigterm_sets_the_stop_event_and_the_old_handler_comes_back() -> None:
    stop = threading.Event()
    before = signal.getsignal(signal.SIGTERM)

    restore = install_stop_handlers(stop)
    try:
        signal.raise_signal(signal.SIGTERM)
        assert stop.is_set()
    finally:
        restore()

    assert signal.getsignal(signal.SIGTERM) == before
