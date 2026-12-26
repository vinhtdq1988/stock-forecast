"""Một chu kỳ của `sa run loop`: `auto` → `monitor` → sao lưu (nếu đến hạn) → `notify`.

Mỗi phần chạy riêng và cô lập lỗi: `auto` lỗi vẫn kiểm tra tình trạng và sao lưu; sao lưu lỗi
không làm hỏng kết quả của `auto`. `notify` đứng cuối để gửi được cả cảnh báo “phiên bị lỡ” và
“sao lưu lỗi” vừa mở. Lỗi được gom vào `CycleResult.failures` thay vì ném ra.
"""

import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from stock_analysis.config.schema import BackupConfig
from stock_analysis.core.models import ALL_SYMBOLS
from stock_analysis.core.ports import Clock, RunRepository
from stock_analysis.pipeline.auto import AutoResult
from stock_analysis.pipeline.backup import STEP as BACKUP_STEP
from stock_analysis.pipeline.backup import BackupResult
from stock_analysis.pipeline.monitor import MonitorResult
from stock_analysis.pipeline.notify import NotifyResult

logger = logging.getLogger(__name__)


@dataclass
class CycleResult:
    """Kết quả một chu kỳ. Phần nào lỗi thì kết quả của nó là `None` và có tên trong `failures`."""

    retry_minutes: int
    run_id: str = ""
    auto: AutoResult | None = None
    monitor: MonitorResult | None = None
    backup: BackupResult | None = None
    notify: NotifyResult | None = None
    failures: dict[str, str] = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return not self.failures


def backup_due(repository: RunRepository, now: datetime, *, every_hours: int) -> bool:
    """Đến hạn khi chưa từng sao lưu thành công, hoặc lần thành công gần nhất đã đủ `every_hours`.

    Lần lỗi không làm lùi hạn, nên sao lưu lỗi được thử lại ở chu kỳ sau.
    """
    finished = [
        run.finished_at
        for run in repository.list_runs(step=BACKUP_STEP, symbol=ALL_SYMBOLS)
        if run.status == "ok" and run.finished_at is not None
    ]
    return not finished or now - max(finished) >= timedelta(hours=every_hours)


def run_cycle(
    *,
    auto: Callable[[], AutoResult],
    monitor: Callable[[], MonitorResult],
    backup: Callable[[], BackupResult],
    notify: Callable[[], NotifyResult],
    repository: RunRepository,
    clock: Clock,
    policy: BackupConfig,
    retry_minutes: int,
) -> CycleResult:
    """Chạy `auto`, `monitor`, `backup` (khi sao lưu tự động bật và đến hạn), rồi `notify`."""
    result = CycleResult(retry_minutes)

    def attempt[T](name: str, action: Callable[[], T]) -> T | None:
        try:
            return action()
        except Exception as error:
            logger.exception("phần %s của chu kỳ lỗi", name, extra={"event": "cycle_part_failed"})
            result.failures[name] = f"{type(error).__name__}: {error}"
            return None

    result.auto = attempt("auto", auto)
    result.monitor = attempt("monitor", monitor)
    if policy.enabled and backup_due(repository, clock.now(), every_hours=policy.every_hours):
        result.backup = attempt("backup", backup)
    result.notify = attempt("notify", notify)
    return result
