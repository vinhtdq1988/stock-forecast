"""Chạy đủ các bước cho một phiên: nạp, chất lượng, điều chỉnh, phân tích (F9.01).

Mỗi bước ghi một dòng cho từng mã; cuối cùng ghi dòng tổng `daily`. Mã lỗi ở một bước thì bỏ
qua các bước sau cho mã đó, mã khác vẫn tiếp tục.
"""

import logging
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Literal

from stock_analysis.core import run_context
from stock_analysis.core.calendar import TradingCalendar
from stock_analysis.core.models import ALL_SYMBOLS, RunRecord, RunStatus, Trigger
from stock_analysis.core.ports import (
    AnalysisRepository,
    Clock,
    EvaluationRepository,
    MarketDataSource,
)
from stock_analysis.pipeline.actions import ActionSources
from stock_analysis.pipeline.adjust import run_adjust
from stock_analysis.pipeline.analyze import AnalysisSetup, AnalyzeResult, run_analyze
from stock_analysis.pipeline.auto_decision import pending_symbols
from stock_analysis.pipeline.evaluate import EvaluateResult, run_evaluate
from stock_analysis.pipeline.ingest import (
    IngestReport,
    SymbolSummary,
    load_file_sets,
    record_runs,
    selected_symbols,
)
from stock_analysis.pipeline.quality import run_quality
from stock_analysis.pipeline.session_state import SessionState, daily_message

logger = logging.getLogger(__name__)

DailyStatus = Literal["ok", "partial", "failed", "waiting"]
STEP = "daily"


@dataclass
class DailyResult:
    """Kết quả `sa run daily` cho một phiên: trạng thái và báo cáo từng bước."""

    run_id: str
    session: date
    status: DailyStatus
    # Với `waiting` và `failed` của nguồn: lý do; ngược lại: tóm tắt các mã chưa xong.
    message: str
    ingest: IngestReport
    analysis: AnalyzeResult | None = None
    # Mã chưa có dự báo thật cho mọi khung và lý do.
    missing: dict[str, str] = field(default_factory=dict)
    # Chấm điểm là bước phụ: lỗi không đổi `status`, chỉ để lại lý do ở `evaluation_error`.
    evaluation: EvaluateResult | None = None
    evaluation_error: str | None = None


def run_daily(
    setup: AnalysisSetup,
    *,
    source: MarketDataSource,
    repository: EvaluationRepository,
    sources: ActionSources,
    calendar: TradingCalendar,
    clock: Clock,
    reports_dir: Path,
    session: date,
    symbols: Sequence[str] | None = None,
    trigger: Trigger = "manual",
) -> DailyResult:
    """Chạy các bước cho `session`, chỉ với `symbols` (mặc định: mọi mã trong cấu hình).

    Một bước ném lỗi thì dòng tổng vẫn ghi lại lý do, rồi lỗi được ném tiếp.
    """
    selected = selected_symbols(setup.config, symbols)
    started_at = clock.now()
    run_id = run_context.current().run_id or run_context.start_run()
    version = setup.version.model_spec_version

    def total_row(status: RunStatus, text: str) -> None:
        repository.save_run(
            RunRecord(
                run_id=run_id,
                step=STEP,
                symbol=ALL_SYMBOLS,
                target_session=session,
                trigger=trigger,
                status=status,
                started_at=started_at,
                finished_at=clock.now(),
                message=daily_message(version, text),
            )
        )

    try:
        result = _run_steps(
            setup,
            source=source,
            repository=repository,
            sources=sources,
            calendar=calendar,
            clock=clock,
            reports_dir=reports_dir,
            session=session,
            selected=selected,
            run_id=run_id,
            trigger=trigger,
        )
    except Exception as error:
        total_row("failed", f"{type(error).__name__}: {error}")
        raise
    if result.status == "waiting":
        total_row("waiting", result.message)
    elif result.missing or result.ingest.source_status == "failed":
        total_row("failed", result.message)
    else:
        # Mọi mã đã xong, kể cả lúc có phương pháp lỗi.
        total_row("ok", result.message)
    return result


def _run_steps(
    setup: AnalysisSetup,
    *,
    source: MarketDataSource,
    repository: EvaluationRepository,
    sources: ActionSources,
    calendar: TradingCalendar,
    clock: Clock,
    reports_dir: Path,
    session: date,
    selected: list[str],
    run_id: str,
    trigger: Trigger,
) -> DailyResult:
    config = setup.config
    version = setup.version.model_spec_version
    started_at = clock.now()
    fetched = source.fetch(session)
    if fetched.status != "ready" or fetched.files is None:
        report = IngestReport(
            symbols=[SymbolSummary(s) for s in selected],
            indices=[SymbolSummary(code) for code in config.universe.indices],
            session=session,
            source_status="waiting" if fetched.status == "not_published" else "failed",
            message=fetched.reason,
        )
        record_runs(
            report,
            repository=repository,
            step="ingest",
            trigger=trigger,
            started_at=started_at,
            clock=clock,
        )
        status: DailyStatus = "waiting" if fetched.status == "not_published" else "failed"
        return DailyResult(run_id, session, status, fetched.reason or "Nguồn chưa có file", report)

    report = load_file_sets(
        [fetched.files], source=source, repository=repository, config=config, symbols=selected
    )
    report.session = session
    record_runs(
        report,
        repository=repository,
        step="ingest",
        trigger=trigger,
        started_at=started_at,
        clock=clock,
    )
    reasons: dict[str, str] = {
        item.symbol: "; ".join(item.errors) for item in report.symbols if item.errors
    }

    analysis = _analyze(
        setup,
        selected=[s for s in selected if s not in reasons],
        reasons=reasons,
        repository=repository,
        sources=sources,
        calendar=calendar,
        clock=clock,
        reports_dir=reports_dir,
        session=session,
        trigger=trigger,
    )
    evaluation, evaluation_error = _evaluate(
        setup,
        selected=selected,
        repository=repository,
        calendar=calendar,
        clock=clock,
        reports_dir=reports_dir,
        session=session,
        run_id=run_id,
        trigger=trigger,
    )

    state = SessionState(repository, config)
    pending = pending_symbols(state.facts(session, version, selected), config.labels.horizons)
    missing = {symbol: _why(symbol, reasons, analysis) for symbol in pending}
    for symbol in reasons:  # mã lỗi trước phân tích luôn chưa xong
        missing.setdefault(symbol, reasons[symbol])
    problems = bool(analysis and any(item.analyzer_errors for item in analysis.symbols))
    if not missing:
        status = "partial" if problems else "ok"
    elif len(missing) == len(selected):
        status = "failed"
    else:
        status = "partial"
    text = "; ".join(f"{symbol}: {reason}" for symbol, reason in missing.items())
    return DailyResult(
        run_id, session, status, text, report, analysis, missing, evaluation, evaluation_error
    )


def _evaluate(
    setup: AnalysisSetup,
    *,
    selected: list[str],
    repository: EvaluationRepository,
    calendar: TradingCalendar,
    clock: Clock,
    reports_dir: Path,
    session: date,
    run_id: str,
    trigger: Trigger,
) -> tuple[EvaluateResult | None, str | None]:
    """Chấm các dự báo đã đáo hạn. Lỗi ở đây không được làm hỏng dự báo mới đã lưu."""
    started_at = clock.now()
    try:
        return (
            run_evaluate(
                setup,
                repository=repository,
                calendar=calendar,
                clock=clock,
                reports_dir=reports_dir,
                data_day=session,
                symbols=selected,
                trigger=trigger,
            ),
            None,
        )
    except Exception as error:  # bước phụ: ghi lại rồi đi tiếp
        logger.exception("chấm điểm lỗi", extra={"event": "daily_evaluate_failed"})
        text = f"{type(error).__name__}: {error}"
        repository.save_run(
            RunRecord(
                run_id=run_id,
                step="evaluate",
                symbol=ALL_SYMBOLS,
                target_session=session,
                trigger=trigger,
                status="failed",
                started_at=started_at,
                finished_at=clock.now(),
                message=text,
            )
        )
        return None, text


def _why(symbol: str, reasons: dict[str, str], analysis: AnalyzeResult | None) -> str:
    if symbol in reasons:
        return reasons[symbol]
    for item in analysis.symbols if analysis else ():
        if item.symbol != symbol:
            continue
        if item.error:
            return item.error
        if item.skip_reasons:
            return "; ".join(item.skip_reasons)
        return "Chưa có dự báo thật cho mọi khung (tạo sau giờ mở cửa phiên kế tiếp)"
    return "Không được phân tích"


def _analyze(
    setup: AnalysisSetup,
    *,
    selected: list[str],
    reasons: dict[str, str],
    repository: AnalysisRepository,
    sources: ActionSources,
    calendar: TradingCalendar,
    clock: Clock,
    reports_dir: Path,
    session: date,
    trigger: Trigger,
) -> AnalyzeResult | None:
    """Chất lượng, điều chỉnh rồi phân tích các mã còn lại; ghi lý do mã nào rơi ra."""
    config = setup.config
    for step in (run_quality, run_adjust):
        if not selected:
            return None
        result = step(
            sources,
            repository=repository,
            config=config,
            calendar=calendar,
            clock=clock,
            reports_dir=reports_dir,
            symbols=selected,
            trigger=trigger,
        )
        for item in result.symbols:
            if item.error is not None:
                reasons[item.symbol] = item.error
        selected = [symbol for symbol in selected if symbol not in reasons]
    if not selected:
        return None
    logger.info("phân tích %s", session, extra={"event": "daily_analyze"})
    return run_analyze(
        setup,
        repository=repository,
        calendar=calendar,
        clock=clock,
        manual=sources.manual,
        symbols=selected,
        as_of=session,
        trigger=trigger,
    )
