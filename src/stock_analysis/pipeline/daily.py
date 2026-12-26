"""Chạy đủ các bước cho một phiên: nạp, chất lượng, điều chỉnh, phân tích (F9.01).

Mỗi bước ghi một dòng cho từng mã; cuối cùng ghi dòng tổng `daily`. Mã lỗi ở một bước thì bỏ
qua các bước sau cho mã đó, mã khác vẫn tiếp tục.
"""

import logging
from collections.abc import Callable, Sequence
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
from stock_analysis.pipeline.auto_decision import SymbolFacts, pending_symbols
from stock_analysis.pipeline.challengers import ChallengerResult, ChallengerRun, run_challengers
from stock_analysis.pipeline.evaluate import EvaluateResult, run_evaluate
from stock_analysis.pipeline.ingest import (
    IngestReport,
    SymbolSummary,
    fetch_with_fallback,
    load_fetched,
    record_runs,
    selected_symbols,
    waiting_or_failed,
)
from stock_analysis.pipeline.quality import run_quality
from stock_analysis.pipeline.session_state import SessionState, daily_message
from stock_analysis.pipeline.steps import (
    STEP_ORDER,
    PostStep,
    PostStepResult,
    StepContext,
    ordered,
)

logger = logging.getLogger(__name__)

DailyStatus = Literal["ok", "partial", "failed", "waiting"]
STEP = "daily"
# Học lại nói về hiện tại, nên chạy bù một ngày cũ không được tạo trạng thái học mới (FR-007).
SKIPPED_IN_BACKFILL = "Bỏ qua: không tái học khi chạy bù; dùng `sa refit` để học ngay"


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
    # Các bước phụ (`monitor`, `learn`, `report`) đã chạy; lỗi ở đây không đổi `status`.
    post_steps: list[PostStepResult] = field(default_factory=list)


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
    steps: Sequence[str] = STEP_ORDER,
    post_steps: Sequence[PostStep] = (),
    backfill: bool = False,
    fallbacks: Sequence[MarketDataSource] = (),
    challengers: Sequence[ChallengerRun] = (),
    extra_data: Callable[[date], object] | None = None,
) -> DailyResult:
    """Chạy các bước cho `session`, chỉ với `symbols` (mặc định: mọi mã trong cấu hình).

    `source` là nguồn chính; nó `failed` thì thử lần lượt `fallbacks` (FR-021).

    `challengers` chạy sau khi dự báo của champion và dòng tổng đã lưu, cho các mã champion vừa
    phân tích. Lỗi của chúng không đổi trạng thái của phiên.

    `extra_data` nạp dữ liệu bổ sung của phiên. Nó chạy sau khi có giá và trước khi phân tích, để cả
    champion lẫn challenger dùng được; chạy bù thì không gọi, vì dữ liệu chỉ nói về hiện tại.

    `steps` chọn bước nào được chạy. `post_steps` là các bước phụ chạy sau `evaluate`, mỗi bước
    cô lập lỗi. `backfill` đánh dấu chạy bù: dự báo bù không bao giờ là dự báo thật, nên `status`
    tính theo “có dự báo cho mọi khung trong lần chạy này”, và bước phụ không được gửi thông báo.

    Một bước chính ném lỗi thì dòng tổng vẫn ghi lại lý do, rồi lỗi được ném tiếp.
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
            wanted=frozenset(steps),
            backfill=backfill,
            fallbacks=fallbacks,
            extra_data=extra_data,
        )
    except Exception as error:
        total_row("failed", f"{type(error).__name__}: {error}")
        raise
    if result.status == "waiting":
        total_row("waiting", result.message)
        return result
    if result.missing or result.ingest.source_status == "failed":
        total_row("failed", result.message)
    else:
        # Mọi mã đã xong, kể cả lúc có phương pháp lỗi.
        total_row("ok", result.message)
    shadow: list[ChallengerResult] = []
    # Chạy lại phiên cũ có thể gặp challenger từng là champion của phiên đó: không so với chính nó.
    rivals = [run for run in challengers if run.challenger.model_spec_version != version]
    if rivals and result.analysis is not None:
        shadow = run_challengers(
            rivals,
            repository=repository,
            calendar=calendar,
            clock=clock,
            manual=sources.manual,
            symbols=[item.symbol for item in result.analysis.symbols],
            session=session,
            trigger=trigger,
        )
    context = StepContext(
        session,
        run_id,
        trigger,
        notify=not backfill,
        symbols=tuple(selected),
        challengers=tuple(shadow),
    )
    wanted = [step for step in ordered(post_steps) if step.name in steps]
    result.post_steps = [
        PostStepResult(step.name, "ok", SKIPPED_IN_BACKFILL)
        if backfill and step.name == "learn"
        else _run_post_step(step, context, repository, clock)
        for step in wanted
    ]
    return result


def _run_post_step(
    step: PostStep, context: StepContext, repository: EvaluationRepository, clock: Clock
) -> PostStepResult:
    """Chạy một bước phụ và ghi một dòng `pipeline_runs`. Lỗi chỉ được ghi lại, không ném tiếp."""
    started_at = clock.now()
    status: Literal["ok", "failed"] = "ok"
    try:
        message = step.run(context).message
    except Exception as error:  # bước phụ: ghi lại rồi đi tiếp
        logger.exception("bước phụ %s lỗi", step.name, extra={"event": "daily_post_step_failed"})
        status, message = "failed", f"{type(error).__name__}: {error}"
    repository.save_run(
        RunRecord(
            run_id=context.run_id,
            step=step.name,
            symbol=ALL_SYMBOLS,
            target_session=context.session,
            trigger=context.trigger,
            status=status,
            started_at=started_at,
            finished_at=clock.now(),
            message=message or None,
        )
    )
    return PostStepResult(step.name, status, message)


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
    wanted: frozenset[str],
    backfill: bool,
    fallbacks: Sequence[MarketDataSource],
    extra_data: Callable[[date], object] | None,
) -> DailyResult:
    config = setup.config
    version = setup.version.model_spec_version
    started_at = clock.now()
    if "ingest" in wanted:
        found = fetch_with_fallback([source, *fallbacks], session)
        fetched = found.result
        if found.source is None or fetched.files is None:
            report = waiting_or_failed(found, selected=selected, config=config, session=session)
            record_runs(
                report,
                repository=repository,
                step="ingest",
                trigger=trigger,
                started_at=started_at,
                clock=clock,
            )
            status: DailyStatus = "waiting" if fetched.status == "not_published" else "failed"
            return DailyResult(
                run_id, session, status, fetched.reason or "Nguồn chưa có file", report
            )

        report = load_fetched(
            found,
            [source, *fallbacks],
            repository=repository,
            config=config,
            symbols=selected,
            session=session,
        )
        record_runs(
            report,
            repository=repository,
            step="ingest",
            trigger=trigger,
            started_at=started_at,
            clock=clock,
        )
    else:
        # Dùng dữ liệu đã nạp: không gọi nguồn.
        report = IngestReport(
            symbols=[SymbolSummary(s) for s in selected],
            indices=[SymbolSummary(code) for code in config.universe.indices],
            session=session,
        )
    reasons: dict[str, str] = {
        item.symbol: "; ".join(item.errors) for item in report.symbols if item.errors
    }

    if extra_data is not None and "analyze" in wanted and not backfill:
        extra_data(session)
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
        wanted=wanted,
    )
    evaluation: EvaluateResult | None = None
    evaluation_error: str | None = None
    if "evaluate" in wanted:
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

    pending: tuple[str, ...] = ()
    if "analyze" in wanted:
        facts = SessionState(repository, config).facts(session, version, selected)
        if backfill:
            facts = _facts_of_run(facts, repository, run_id)
        pending = pending_symbols(facts, config.labels.horizons)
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


def _facts_of_run(
    facts: list[SymbolFacts], repository: EvaluationRepository, run_id: str
) -> list[SymbolFacts]:
    """Thay “khung có dự báo thật” bằng “khung có dự báo trong lần chạy này” (chạy bù)."""
    made: dict[str, set[str]] = {}
    for forecast in repository.load_forecasts(run_id=run_id):
        made.setdefault(forecast.symbol, set()).add(forecast.horizon)
    return [
        SymbolFacts(item.symbol, frozenset(made.get(item.symbol, ())), item.settled_skip)
        for item in facts
    ]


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
        if item.blocked_reasons:
            return "Bị cổng chất lượng chặn: " + "; ".join(item.blocked_reasons)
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
    wanted: frozenset[str],
) -> AnalyzeResult | None:
    """Chất lượng, điều chỉnh rồi phân tích các mã còn lại; ghi lý do mã nào rơi ra."""
    config = setup.config
    chosen = [
        step for name, step in (("quality", run_quality), ("adjust", run_adjust)) if name in wanted
    ]
    for step in chosen:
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
    if not selected or "analyze" not in wanted:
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
