"""Dòng `schedule_install`: mốc bắt đầu đếm phiên bị lỡ của `sa health` và cảnh báo
`pipeline_missed`.

Trên Windows dòng này do `sa schedule install` ghi; trên Linux do chu kỳ đầu tiên của
`sa run loop` ghi. Thiếu dòng này thì không có mốc, nên không phiên nào được coi là bị lỡ.
"""

from stock_analysis.core.models import ALL_SYMBOLS, RunRecord
from stock_analysis.core.ports import Clock, RunRepository
from stock_analysis.pipeline.health import INSTALL_STEP


def record_first_install(
    repository: RunRepository, clock: Clock, *, run_id: str, message: str
) -> bool:
    """Ghi một dòng `schedule_install` nếu chưa có. Trả đúng khi vừa ghi."""
    if repository.list_runs(step=INSTALL_STEP):
        return False
    now = clock.now()
    repository.save_run(
        RunRecord(
            run_id=run_id,
            step=INSTALL_STEP,
            symbol=ALL_SYMBOLS,
            trigger="manual",
            status="ok",
            started_at=now,
            finished_at=now,
            message=message,
        )
    )
    return True
