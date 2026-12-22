"""Vòng lặp của `sa run loop`: chạy một chu kỳ, chờ, lặp lại cho tới khi nhận `SIGTERM`.

- Một chu kỳ lỗi chỉ được ghi log rồi vòng lặp chạy tiếp.
- Sau mỗi chu kỳ (kể cả chu kỳ lỗi) vòng lặp ghi file nhịp tim; `HEALTHCHECK` của container
  xem tuổi file này để biết vòng lặp còn sống.
- `sleep` và `stop` được tiêm vào nên test không phải chờ thật.
"""

import logging
import signal
import threading
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from types import FrameType

logger = logging.getLogger(__name__)

# Tên file nhịp tim trong thư mục `artifacts`; `HEALTHCHECK` của container đọc đúng tên này.
HEARTBEAT_FILE = "loop.heartbeat"
# Thời gian chờ khi một chu kỳ lỗi, nên không biết cấu hình đòi chờ bao lâu.
DEFAULT_FALLBACK_SECONDS = 15 * 60.0


@dataclass
class LoopReport:
    """Số chu kỳ đã chạy, số chu kỳ lỗi và thông báo của lỗi gần nhất."""

    cycles: int = 0
    failures: int = 0
    last_error: str | None = None


def _beat(heartbeat: Path, now: datetime) -> None:
    """Ghi file nhịp tim. Không ghi được thì chỉ cảnh báo: không để nó dừng vòng lặp."""
    try:
        heartbeat.parent.mkdir(parents=True, exist_ok=True)
        heartbeat.write_text(now.isoformat() + "\n", encoding="utf-8")
    except OSError as error:
        logger.warning("không ghi được file nhịp tim %s: %s", heartbeat, error)


def run_loop(
    cycle: Callable[[], float],
    *,
    heartbeat: Path,
    now: Callable[[], datetime],
    sleep: Callable[[float], object],
    stop: threading.Event,
    once: bool = False,
    fallback_seconds: float = DEFAULT_FALLBACK_SECONDS,
) -> LoopReport:
    """Chạy `cycle` lặp lại. `cycle` trả số giây chờ trước chu kỳ sau.

    Dừng khi `once`, hoặc khi `stop` được đặt (trong lúc chạy hoặc trong lúc chờ). Chu kỳ đang
    chạy luôn được chạy xong trước.
    """
    report = LoopReport()
    while True:
        try:
            wait = cycle()
        except Exception as error:
            logger.exception("chu kỳ lỗi, vòng lặp chạy tiếp", extra={"event": "cycle_failed"})
            report.failures += 1
            report.last_error = f"{type(error).__name__}: {error}"
            wait = fallback_seconds
        report.cycles += 1
        _beat(heartbeat, now())
        if once or stop.is_set():
            return report
        sleep(wait)
        if stop.is_set():
            return report


def install_stop_handlers(stop: threading.Event) -> Callable[[], None]:
    """`SIGTERM` và `SIGINT` đặt `stop`. Trả hàm trả lại các xử lý tín hiệu cũ."""

    def handler(signum: int, frame: FrameType | None) -> None:
        logger.info("nhận tín hiệu %s, sẽ dừng sau chu kỳ hiện tại", signum)
        stop.set()

    signals = (signal.SIGTERM, signal.SIGINT)
    previous = {number: signal.signal(number, handler) for number in signals}

    def restore() -> None:
        for number, old in previous.items():
            signal.signal(number, old)

    return restore
