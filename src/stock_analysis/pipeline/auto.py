"""`sa run auto`: tự xét có việc cần làm không rồi chạy (F9.02, R8)."""

import logging
import uuid
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Literal

from stock_analysis.config.schema import AppConfig
from stock_analysis.core import run_context
from stock_analysis.core.calendar import TradingCalendar
from stock_analysis.core.models import ALL_SYMBOLS, RunRecord
from stock_analysis.core.ports import AnalysisRepository, Clock, MarketDataSource, RunLock
from stock_analysis.pipeline.actions import ActionSources
from stock_analysis.pipeline.analyze import AnalysisSetup
from stock_analysis.pipeline.auto_decision import Action, Decision, decide
from stock_analysis.pipeline.challengers import ChallengerRun
from stock_analysis.pipeline.daily import STEP, DailyResult, run_daily
from stock_analysis.pipeline.session_state import (
    SessionState,
    daily_message,
    is_missed_record,
)
from stock_analysis.pipeline.steps import PostStep

logger = logging.getLogger(__name__)


@dataclass
class AutoResult:
    """Kết quả một lần `sa run auto`: việc đã làm, phiên đích và lý do."""

    action: Action
    session: date
    # Các mã chưa xong lúc quyết định.
    symbols: tuple[str, ...]
    reason: str
    # `ok` cả khi chưa tới giờ, đã xong hoặc đang chờ nguồn.
    status: Literal["ok", "partial", "failed"] = "ok"
    daily: DailyResult | None = None


def _record_missed(
    decision: Decision, *, repository: AnalysisRepository, clock: Clock, version: str
) -> bool:
    """Ghi phiên bị lỡ một lần. Trả đúng khi vừa ghi."""
    recorded = any(
        run.target_session == decision.session and is_missed_record(run)
        for run in repository.list_runs(step=STEP, symbol=ALL_SYMBOLS)
    )
    if recorded:
        return False
    now = clock.now()
    logger.error(decision.reason, extra={"event": "session_missed"})
    repository.save_run(
        RunRecord(
            run_id=run_context.current().run_id or str(uuid.uuid4()),
            step=STEP,
            symbol=ALL_SYMBOLS,
            target_session=decision.session,
            trigger="auto",
            status="failed",
            started_at=now,
            finished_at=now,
            message=daily_message(version, decision.reason),
        )
    )
    return True


def run_auto(
    setup_for: Callable[[date], AnalysisSetup],
    *,
    config: AppConfig,
    source: MarketDataSource,
    repository: AnalysisRepository,
    sources: ActionSources,
    calendar: TradingCalendar,
    clock: Clock,
    lock: RunLock,
    reports_dir: Path,
    post_steps: Sequence[PostStep] = (),
    fallbacks: Sequence[MarketDataSource] = (),
    challengers: Sequence[ChallengerRun] = (),
    extra_data: Callable[[date], object] | None = None,
) -> AutoResult:
    """Giữ khóa, quyết định theo lịch và dữ liệu đã lưu, rồi chạy các bước khi cần.

    `post_steps` (`monitor`, `report`) được truyền xuống `run_daily`: thiếu chúng thì trên máy
    chủ, nơi chỉ có `run_auto`, các bước phụ không bao giờ chạy.

    `setup_for` trả mô hình champion của một phiên, vì phiên cần chạy chỉ biết sau khi xét lịch.
    `config` là cấu hình gốc, dùng để đọc lịch; phần này không đổi theo champion."""

    def version_of(session: date) -> str:
        return setup_for(session).version.model_spec_version

    with lock.hold():
        state = SessionState(repository, config)
        decision = decide(
            now=clock.now(),
            calendar=calendar,
            schedule=config.schedule,
            market=config.market_rules,
            horizons=config.labels.horizons,
            facts_of=lambda session: state.facts(session, version_of(session)),
        )
        result = AutoResult(decision.action, decision.session, decision.symbols, decision.reason)
        if decision.action == "exit":
            return result
        if decision.action == "missed":
            version = version_of(decision.session)
            if _record_missed(decision, repository=repository, clock=clock, version=version):
                result.status = "failed"
            return result

        daily = run_daily(
            setup_for(decision.session),
            source=source,
            repository=repository,
            sources=sources,
            calendar=calendar,
            clock=clock,
            reports_dir=reports_dir,
            session=decision.session,
            symbols=list(decision.symbols),
            trigger="auto",
            post_steps=post_steps,
            fallbacks=fallbacks,
            challengers=challengers,
            extra_data=extra_data,
        )
        result.daily = daily
        result.status = "ok" if daily.status == "waiting" else daily.status
        if daily.status != "ok" and daily.message:
            result.reason = daily.message
        return result
