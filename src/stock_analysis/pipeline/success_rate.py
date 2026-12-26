"""Tỷ lệ phiên chạy thành công (spec 003, FR-020). Hàm thuần."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date

from stock_analysis.core.models import ALL_SYMBOLS, RunRecord


@dataclass(frozen=True)
class SuccessRate:
    """Số phiên của từng nhóm. `failed` gồm cả phiên bị lỡ và phiên thiếu một phần dự báo."""

    first_try: int = 0
    after_retry: int = 0
    failed: int = 0

    @property
    def total(self) -> int:
        return self.first_try + self.after_retry + self.failed

    @property
    def rate(self) -> float | None:
        """Phần phiên thành công, kể cả sau khi thử lại; `None` khi chưa có phiên nào."""
        return (self.first_try + self.after_retry) / self.total if self.total else None


def _was_retried(rows: Sequence[RunRecord]) -> bool:
    """Có lần chạy lỗi trước lần thành công đầu tiên. Chờ nguồn (`waiting`) không phải là lỗi."""
    for row in sorted(rows, key=lambda row: row.started_at):
        if row.status == "ok":
            return False
        if row.status == "failed":
            return True
    return False


def success_rate(sessions: Mapping[date, bool], runs: Sequence[RunRecord]) -> SuccessRate:
    """`sessions` là các phiên giao dịch đã có kết luận, kèm phiên đó có đủ dự báo thật hay không.

    `runs` là nhật ký chạy; chỉ dòng tổng `daily` của phiên được xét.
    """
    totals: dict[date, list[RunRecord]] = {}
    for run in runs:
        if run.step == "daily" and run.symbol == ALL_SYMBOLS and run.target_session is not None:
            totals.setdefault(run.target_session, []).append(run)
    done = [day for day, complete in sessions.items() if complete]
    retried = sum(_was_retried(totals.get(day, [])) for day in done)
    return SuccessRate(
        first_try=len(done) - retried, after_retry=retried, failed=len(sessions) - len(done)
    )
