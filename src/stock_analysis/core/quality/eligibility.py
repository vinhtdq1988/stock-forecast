"""Mã có đủ điều kiện phân tích hay không, và lý do (`data-model.md`, `data_quality_issues`).

Lỗi về bốn mức giá không chặn ở Phase 1. Chỉ có hai loại lý do:

- Lý do từ dữ liệu: chưa đủ lịch sử, tạm ngừng giao dịch, không có giá tại ngày phân tích.
- Lý do chưa kiểm tra: có dữ liệu hoặc sự kiện mới hơn lần `quality`, `adjust` gần nhất.
"""

from collections.abc import Collection
from dataclasses import dataclass
from datetime import date, datetime

from stock_analysis.core.models import Instrument


@dataclass(frozen=True)
class StepRun:
    """Lần chạy `ok` gần nhất của `quality` hoặc `adjust` cho một mã."""

    at: datetime
    actions_hash: str | None


def data_skip_reasons(
    instrument: Instrument,
    price_dates: Collection[date],
    *,
    as_of: date,
    min_history_sessions: int,
    history_start: date,
) -> tuple[str, ...]:
    """Lý do đến từ chính dữ liệu của mã; chạy lại lệnh kiểm tra không làm chúng mất đi."""
    reasons = []
    if instrument.suspended_from is not None and as_of >= instrument.suspended_from:
        reasons.append(f"Đang tạm ngừng giao dịch từ {instrument.suspended_from}")
    sessions = sum(1 for day in price_dates if history_start <= day <= as_of)
    if sessions < min_history_sessions:
        reasons.append(
            f"Chưa đủ lịch sử: {sessions} phiên từ {history_start}, cần {min_history_sessions}"
        )
    if as_of not in set(price_dates):
        reasons.append(f"Mã không có giá tại ngày {as_of}")
    return tuple(reasons)


def freshness_skip_reasons(
    *,
    last_ingest: datetime | None,
    last_quality: StepRun | None,
    last_adjust: StepRun | None,
    actions_hash: str,
) -> tuple[str, ...]:
    """Lý do do chưa chạy lại kiểm tra; luôn kèm lệnh cần chạy.

    `last_ingest` là lúc lần `ingest` hoặc `reprocess` `ok` gần nhất xong. `actions_hash` là
    giá trị tính từ cấu hình hiện tại.
    """
    reasons = []
    for command, run in (("sa quality", last_quality), ("sa adjust", last_adjust)):
        if run is None:
            reasons.append(f"Dữ liệu chưa được kiểm tra, hãy chạy `{command}`")
        elif last_ingest is not None and run.at < last_ingest:
            reasons.append(f"Có dữ liệu mới nạp sau lần kiểm tra, hãy chạy `{command}`")
        elif run.actions_hash != actions_hash:
            reasons.append(f"Danh sách sự kiện đã đổi, hãy chạy `{command}`")
    return tuple(reasons)


def skip_reasons(
    *,
    instrument: Instrument,
    price_dates: Collection[date],
    as_of: date,
    min_history_sessions: int,
    history_start: date,
    last_ingest: datetime | None,
    last_quality: StepRun | None,
    last_adjust: StepRun | None,
    actions_hash: str,
) -> tuple[str, ...]:
    """Lý do bỏ qua mã tại ngày `as_of`; rỗng nghĩa là được phân tích."""
    return data_skip_reasons(
        instrument,
        price_dates,
        as_of=as_of,
        min_history_sessions=min_history_sessions,
        history_start=history_start,
    ) or freshness_skip_reasons(
        last_ingest=last_ingest,
        last_quality=last_quality,
        last_adjust=last_adjust,
        actions_hash=actions_hash,
    )
