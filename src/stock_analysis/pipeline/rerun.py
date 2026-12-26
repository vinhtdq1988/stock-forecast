"""`sa rerun`: chạy lại hoặc chạy bù một khoảng ngày (F9.03, FR-007).

Mỗi ngày là một lần `run_daily` với `run_id` riêng. Dự báo bù tạo sau giờ mở cửa phiên kế
tiếp nên không bao giờ là dự báo thật; `build_health` vẫn coi phiên đó là lỡ.
"""

import logging
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Literal

from stock_analysis.config.schema import AppConfig
from stock_analysis.core import run_context
from stock_analysis.core.calendar import TradingCalendar
from stock_analysis.core.errors import ConfigError
from stock_analysis.core.ports import Clock, EvaluationRepository, MarketDataSource
from stock_analysis.pipeline.actions import ActionSources
from stock_analysis.pipeline.analyze import AnalysisSetup
from stock_analysis.pipeline.daily import DailyResult, run_daily
from stock_analysis.pipeline.ingest import latest_session
from stock_analysis.pipeline.steps import STEP_ORDER, PostStep

logger = logging.getLogger(__name__)

RerunStatus = Literal["ok", "partial", "failed"]


@dataclass
class RerunDay:
    """Kết quả của một ngày: kết quả `run_daily`, hoặc lỗi nếu ngày đó ném lỗi."""

    session: date
    run_id: str
    daily: DailyResult | None = None
    error: str | None = None

    @property
    def status(self) -> Literal["ok", "partial", "failed", "waiting"]:
        if self.daily is None:
            return "failed"
        return self.daily.status

    @property
    def reason(self) -> str:
        """Vì sao ngày chưa xong; rỗng khi ngày `ok`."""
        if self.error is not None:
            return self.error
        if self.daily is None or self.status == "ok":
            return ""
        return self.daily.message


@dataclass
class RerunResult:
    """Kết quả cả khoảng ngày."""

    days: list[RerunDay]

    @property
    def status(self) -> RerunStatus:
        """`ok` khi mọi ngày xong; `failed` khi không ngày nào có dự báo; còn lại `partial`."""
        if all(day.status == "ok" for day in self.days):
            return "ok"
        if any(day.status in ("ok", "partial") for day in self.days):
            return "partial"
        return "failed"


def run_rerun(
    setup_for: Callable[[date], AnalysisSetup],
    *,
    config: AppConfig,
    source: MarketDataSource,
    repository: EvaluationRepository,
    sources: ActionSources,
    calendar: TradingCalendar,
    clock: Clock,
    reports_dir: Path,
    start: date,
    end: date,
    steps: Sequence[str] = STEP_ORDER,
    symbols: Sequence[str] | None = None,
    post_steps: Sequence[PostStep] = (),
    fallbacks: Sequence[MarketDataSource] = (),
) -> RerunResult:
    """Chạy lại từng phiên trong `[start, end]`, cũ nhất trước.

    `end` không được sau phiên gần nhất. Một ngày lỗi (ví dụ thiếu file) không chặn các ngày khác.
    Bước `monitor` chỉ chạy với phiên gần nhất, vì cảnh báo nói về hiện tại. Bước `learn` không
    chạy ở ngày nào; `run_daily` ghi rõ là đã bỏ qua khi `backfill=True`.

    `setup_for` trả mô hình champion của một phiên. Mọi ngày được hỏi trước khi chạy ngày đầu, nên
    champion sai cấu hình dừng cả lệnh khi chưa ghi gì.
    """
    latest = latest_session(clock, calendar, config)
    if start > end:
        raise ConfigError(f"--from {start} sau --to {end}")
    if end > latest:
        raise ConfigError(f"--to {end} sau phiên gần nhất {latest}")
    days = calendar.trading_days(start, end)
    if not days:
        raise ConfigError(f"Từ {start} đến {end} không có phiên giao dịch nào")

    setups = {day: setup_for(day) for day in days}

    results: list[RerunDay] = []
    for day in days:
        run_id = run_context.start_run()
        wanted = [step for step in steps if step != "monitor" or day == latest]
        entry = RerunDay(day, run_id)
        try:
            entry.daily = run_daily(
                setups[day],
                source=source,
                repository=repository,
                sources=sources,
                calendar=calendar,
                clock=clock,
                reports_dir=reports_dir,
                session=day,
                symbols=symbols,
                trigger="manual",
                steps=wanted,
                post_steps=post_steps,
                backfill=True,
                fallbacks=fallbacks,
            )
        except Exception as error:  # một ngày lỗi không chặn các ngày khác
            logger.exception("chạy bù %s lỗi", day, extra={"event": "rerun_day_failed"})
            entry.error = f"{type(error).__name__}: {error}"
        results.append(entry)
    return RerunResult(results)
