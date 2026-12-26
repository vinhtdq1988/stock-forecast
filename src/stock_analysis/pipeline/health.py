"""Trạng thái từng phiên, ngày dữ liệu mới nhất và dung lượng kho thô (F10.03).

Phiên được suy ra từ lịch giao dịch, nên vẫn thấy phiên bị lỡ khi máy tắt cả ngày.
"""

from collections.abc import Callable, Collection, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime, time
from typing import Literal
from zoneinfo import ZoneInfo

from stock_analysis.config.schema import AppConfig
from stock_analysis.core.calendar import TradingCalendar
from stock_analysis.core.models import RunRecord
from stock_analysis.core.ports import AnalysisRepository, Clock
from stock_analysis.pipeline.auto_decision import (
    SymbolFacts,
    pending_symbols,
    session_deadline,
    target_session,
)
from stock_analysis.pipeline.session_state import (
    SessionState,
    is_missed_record,
    message_text,
    message_version,
)
from stock_analysis.pipeline.success_rate import SuccessRate, success_rate

SessionStatus = Literal["waiting", "complete", "partial", "failed"]
INSTALL_STEP = "schedule_install"
NO_RUN = "Không có lần chạy nào"


@dataclass(frozen=True)
class SessionHealth:
    """`missed`: phiên quá hạn mà không có lần chạy nào, hoặc đã được ghi là bị lỡ.

    `missing`: mã chưa xong và lý do.
    """

    session: date
    status: SessionStatus
    missed: bool
    model_spec_version: str
    missing: dict[str, str] = field(default_factory=dict)


@dataclass
class HealthReport:
    """Báo cáo sức khỏe: lần chạy gần nhất, ngày dữ liệu mới nhất, dung lượng, từng phiên."""

    last_run: RunRecord | None
    latest_data: date | None
    raw_bytes: int
    # Phiên đầu tiên được xét; `None` khi chưa cài lịch và cấu hình không đặt `active_from`.
    start: date | None
    sessions: list[SessionHealth]
    # Chỉ tính phiên đã có kết luận; phiên còn kịp chạy thì chưa tính.
    success: SuccessRate = SuccessRate()

    @property
    def problems(self) -> list[SessionHealth]:
        """Các phiên bị lỡ hoặc thất bại."""
        return [item for item in self.sessions if item.status == "failed"]


def _reason(symbol: str, rows: Sequence[RunRecord]) -> str:
    """Lý do mã chưa xong: dòng phân tích của mã, nếu không thì dòng tổng của phiên."""
    for row in reversed(rows):
        if row.step == "analyze" and row.symbol == symbol and row.status != "ok" and row.message:
            return row.message
    for row in reversed(rows):
        if row.step == "daily" and (text := message_text(row.message)):
            own = [part for part in text.split("; ") if part.startswith(f"{symbol}: ")]
            return own[0].removeprefix(f"{symbol}: ") if own else text
    return "Không có lý do được ghi lại" if rows else NO_RUN


def build_health(
    *,
    now: datetime,
    calendar: TradingCalendar,
    first_run_time: time,
    open_time: time,
    timezone: str,
    horizons: Collection[str],
    runs: Sequence[RunRecord],
    facts_of: Callable[[date, str], Sequence[SymbolFacts]],
    current_version: str,
    start: date | None,
    latest_data: date | None,
    raw_bytes: int,
) -> HealthReport:
    """`runs` là mọi dòng nhật ký, cũ nhất trước.

    Mỗi phiên được xét theo phiên bản mô hình của lần chạy gần nhất cho phiên đó, nên đổi cấu
    hình hôm nay không làm phiên cũ thành thiếu dự báo.
    """
    by_session: dict[date, list[RunRecord]] = {}
    for run in runs:
        if run.target_session is not None:
            by_session.setdefault(run.target_session, []).append(run)

    days: list[date] = []
    if start is not None:
        end = target_session(
            now, calendar=calendar, first_run_time=first_run_time, timezone=timezone
        )
        if start <= end:
            days = calendar.trading_days(start, end)

    sessions = []
    for day in days:
        rows = sorted(by_session.get(day, []), key=lambda run: run.started_at)
        versions = [message_version(row.message) for row in rows if row.step == "daily"]
        version = next((found for found in reversed(versions) if found), current_version)
        facts = facts_of(day, version)
        pending = pending_symbols(facts, horizons)
        deadline = session_deadline(day, calendar=calendar, open_time=open_time, timezone=timezone)
        status: SessionStatus
        if not pending:
            status = "complete"
        elif now < deadline:
            status = "waiting"
        else:
            status = "partial" if len(pending) < len(facts) else "failed"
        sessions.append(
            SessionHealth(
                session=day,
                status=status,
                missed=status == "failed" and (not rows or any(map(is_missed_record, rows))),
                model_spec_version=version,
                missing={symbol: _reason(symbol, rows) for symbol in pending},
            )
        )

    logged = [run for run in runs if run.step != INSTALL_STEP]
    # `reversed` để cùng thời điểm thì lấy dòng ghi sau.
    last_run = max(reversed(logged), key=lambda run: run.started_at, default=None)
    settled = {
        item.session: item.status == "complete" for item in sessions if item.status != "waiting"
    }
    return HealthReport(
        last_run, latest_data, raw_bytes, start, sessions, success_rate(settled, runs)
    )


def collect_health(
    *,
    repository: AnalysisRepository,
    config: AppConfig,
    calendar: TradingCalendar,
    clock: Clock,
    current_version: str,
    since: date | None = None,
) -> HealthReport:
    """Đọc cơ sở dữ liệu rồi dựng báo cáo.

    Mốc bắt đầu: `since`, rồi `schedule.active_from`, rồi ngày cài lịch lần đầu.
    """
    runs = repository.list_runs()
    start = since or config.schedule.active_from
    if start is None:
        zone = ZoneInfo(config.market_rules.timezone)
        installed = [run.started_at for run in runs if run.step == INSTALL_STEP]
        start = min(installed).astimezone(zone).date() if installed else None

    latest = []
    for item in config.universe.symbols:
        bars = repository.load_bars(item.symbol)
        if not bars.empty:
            latest.append(bars["date"].max().date())

    state = SessionState(repository, config)
    return build_health(
        now=clock.now(),
        calendar=calendar,
        first_run_time=config.schedule.first_run_time,
        open_time=config.market_rules.open_time,
        timezone=config.market_rules.timezone,
        horizons=config.labels.horizons,
        runs=runs,
        facts_of=state.facts,
        current_version=current_version,
        start=start,
        latest_data=max(latest, default=None),
        raw_bytes=sum(file.size_bytes for file in repository.load_raw_files()),
    )
