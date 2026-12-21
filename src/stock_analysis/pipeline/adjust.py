"""Điều chỉnh giá, so với CafeF, kiểm tra lại nhảy giá và ghi báo cáo (F3.03)."""

import logging
import uuid
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from stock_analysis.config.schema import AppConfig
from stock_analysis.core import run_context
from stock_analysis.core.adjustment.compare import compare_adjusted
from stock_analysis.core.adjustment.series import adjust_series
from stock_analysis.core.calendar import TradingCalendar
from stock_analysis.core.models import (
    AdjustmentMismatch,
    CorporateAction,
    QualityIssue,
    RunRecord,
    RunStatus,
    Trigger,
)
from stock_analysis.core.ports import ActionsRepository, Clock
from stock_analysis.core.quality.series import price_jumps
from stock_analysis.pipeline.actions import ActionSources, load_actions
from stock_analysis.pipeline.ingest import selected_symbols
from stock_analysis.pipeline.quality import NO_DATA, StepStatus, step_status
from stock_analysis.reporting.adjustment_report import SymbolSection, write_adjustment_report

logger = logging.getLogger(__name__)


@dataclass
class SymbolAdjustment:
    """`verified`, `unverified` đếm số **ngày** sự kiện từ `analysis.history_start`."""

    symbol: str
    sessions: int = 0
    verified: int = 0
    unverified: int = 0
    mismatches: list[AdjustmentMismatch] = field(default_factory=list)
    jumps: list[QualityIssue] = field(default_factory=list)
    actions_hash: str = ""
    skipped: list[str] = field(default_factory=list)
    status: RunStatus = "ok"
    error: str | None = None


@dataclass
class AdjustResult:
    """Kết quả bước `adjust`: từng mã, cảnh báo và đường dẫn báo cáo."""

    run_id: str
    report_path: Path
    symbols: list[SymbolAdjustment]
    warnings: list[str]

    @property
    def status(self) -> StepStatus:
        return step_status([item.error for item in self.symbols])


@dataclass
class Suggestions:
    """Sự kiện chưa xác minh, để người dùng tra nguồn và nhập vào file."""

    actions: list[CorporateAction]
    warnings: list[str]


def _adjust_symbol(
    item: SymbolAdjustment,
    actions: Sequence[CorporateAction],
    *,
    repository: ActionsRepository,
    config: AppConfig,
    source_id: str,
    notes: Mapping[tuple[str, date], str],
) -> None:
    symbol = item.symbol
    bars = repository.load_bars(symbol)
    if bars.empty:
        item.skipped, item.status = [NO_DATA], "skipped"
        return
    as_of = bars["date"].max().date()
    adjusted = adjust_series(bars, actions, as_of=as_of)
    mismatches = compare_adjusted(
        adjusted,
        repository.load_source_adjusted(symbol, source_id)[["date", "close"]],
        actions,
        mismatch_threshold=config.quality.source_mismatch_threshold,
        change_tolerance=config.corporate_actions.inferred_min_change,
    )
    mismatches = [
        m.model_copy(update={"explanation": notes[symbol, m.change_date]})
        if (symbol, m.change_date) in notes
        else m
        for m in mismatches
    ]
    history_start = config.analysis.history_start
    exchange = next(i.exchange for i in config.universe.symbols if i.symbol == symbol)
    jumps = price_jumps(
        adjusted,
        band=config.market_rules.exchanges[exchange].price_band,
        tolerance=config.quality.price_jump_tolerance,
        event_dates=(),
    )
    repository.save_symbol_adjustment(symbol, adjusted, mismatches)

    days = {a.ex_date for a in actions if history_start <= a.ex_date <= as_of}
    unverified = {a.ex_date for a in actions if not a.verified} & days
    item.sessions = len(adjusted)
    item.verified, item.unverified = len(days - unverified), len(unverified)
    item.mismatches = mismatches
    item.jumps = [j for j in jumps if j.date >= history_start]


def run_adjust(
    sources: ActionSources,
    *,
    repository: ActionsRepository,
    config: AppConfig,
    calendar: TradingCalendar,
    clock: Clock,
    reports_dir: Path,
    symbols: Sequence[str] | None = None,
    notes: Mapping[tuple[str, date], str] | None = None,
    trigger: Trigger = "manual",
) -> AdjustResult:
    """Điều chỉnh giá từng mã bằng mọi sự kiện đến ngày dữ liệu mới nhất.

    Còn sự kiện chưa xác minh hoặc còn chỗ lệch vẫn là thành công; chúng nằm trong báo cáo.
    """
    selected = selected_symbols(config, symbols)
    started_at = clock.now()
    run_id = run_context.current().run_id or str(uuid.uuid4())
    loaded = load_actions(
        sources,
        repository=repository,
        config=config,
        calendar=calendar,
        clock=clock,
        symbols=selected,
    )

    items = []
    for loaded_item in loaded.symbols:
        item = SymbolAdjustment(
            loaded_item.symbol, actions_hash=loaded_item.actions_hash, error=loaded_item.error
        )
        items.append(item)
        with run_context.scope(symbol=item.symbol):
            if item.error is None:
                try:
                    _adjust_symbol(
                        item,
                        loaded_item.actions,
                        repository=repository,
                        config=config,
                        source_id=sources.data_source.id,
                        notes=notes or {},
                    )
                except Exception as error:  # cô lập lỗi theo mã
                    logger.exception("không điều chỉnh được", extra={"event": "adjust_failed"})
                    item.error = str(error)
            if item.error is not None:
                item.status = "failed"
        repository.save_run(
            RunRecord(
                run_id=run_id,
                step="adjust",
                symbol=item.symbol,
                trigger=trigger,
                status=item.status,
                started_at=started_at,
                finished_at=clock.now(),
                message=item.error or "; ".join(item.skipped) or None,
                actions_hash=item.actions_hash,
            )
        )

    path = reports_dir / "adjustment" / f"{run_id}.md"
    write_adjustment_report(
        path,
        run_id=run_id,
        created_at=started_at,
        history_start=config.analysis.history_start,
        symbols=[
            SymbolSection(i.symbol, i.sessions, i.verified, i.unverified, i.mismatches, i.jumps)
            for i in items
            if i.status == "ok"
        ],
        skipped={i.symbol: i.skipped for i in items if i.skipped},
        errors={i.symbol: i.error for i in items if i.error is not None},
        warnings=loaded.warnings,
    )
    return AdjustResult(run_id, path, items, loaded.warnings)


def suggest_actions(
    sources: ActionSources,
    *,
    repository: ActionsRepository,
    config: AppConfig,
    calendar: TradingCalendar,
    clock: Clock,
    symbols: Sequence[str] | None = None,
) -> Suggestions:
    """Sự kiện chưa xác minh từ `analysis.history_start`. Không ghi gì."""
    loaded = load_actions(
        sources,
        repository=repository,
        config=config,
        calendar=calendar,
        clock=clock,
        symbols=selected_symbols(config, symbols),
        preview=True,
    )
    return Suggestions(
        actions=[
            action
            for item in loaded.symbols
            for action in item.actions
            if not action.verified and action.ex_date >= config.analysis.history_start
        ],
        warnings=loaded.warnings,
    )
