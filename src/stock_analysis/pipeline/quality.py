"""Kiểm tra chất lượng dữ liệu và ghi báo cáo (F3.01, F3.02)."""

import logging
import uuid
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Literal

from stock_analysis.config.schema import AppConfig
from stock_analysis.core import run_context
from stock_analysis.core.calendar import TradingCalendar
from stock_analysis.core.errors import ConfigError
from stock_analysis.core.models import (
    CorporateAction,
    Instrument,
    QualityIssue,
    RunRecord,
    RunStatus,
    Trigger,
)
from stock_analysis.core.ports import Clock, QualityRunRepository
from stock_analysis.core.quality.bars import check_bars
from stock_analysis.core.quality.calendar import (
    extra_days,
    file_date_gaps,
    index_vs_calendar,
    missing_days,
    stale,
)
from stock_analysis.core.quality.eligibility import data_skip_reasons
from stock_analysis.core.quality.series import insufficient_history, price_jumps, zero_volume
from stock_analysis.pipeline.actions import ActionSources, load_actions
from stock_analysis.pipeline.ingest import latest_session, selected_symbols
from stock_analysis.reporting.quality_report import write_quality_report

logger = logging.getLogger(__name__)

StepStatus = Literal["ok", "partial", "failed"]
# Vấn đề của cả chuỗi giá: `--from`, `--to` không lọc chúng.
_WHOLE_SERIES = ("Q_STALE", "Q_INSUFFICIENT")
NO_DATA = "Chưa có dữ liệu, hãy chạy `sa ingest`"


def step_status(errors: Sequence[str | None]) -> StepStatus:
    """`failed` khi mọi mã đều lỗi, `partial` khi chỉ một số mã lỗi."""
    failed = sum(error is not None for error in errors)
    if not failed:
        return "ok"
    return "failed" if failed == len(errors) else "partial"


@dataclass
class SymbolQuality:
    """Kết quả kiểm tra chất lượng của một mã: số vấn đề theo quy tắc và lý do bị bỏ qua."""

    symbol: str
    issues: dict[str, int] = field(default_factory=dict)
    skipped: list[str] = field(default_factory=list)
    status: RunStatus = "ok"
    error: str | None = None


@dataclass
class QualityResult:
    """Kết quả bước `quality`: từng mã, từng chỉ số, cảnh báo và đường dẫn báo cáo."""

    run_id: str
    report_path: Path
    symbols: list[SymbolQuality]
    indices: dict[str, dict[str, int]]
    warnings: list[str]

    @property
    def status(self) -> StepStatus:
        return step_status([item.error for item in self.symbols])


@dataclass(frozen=True)
class _Checker:
    repository: QualityRunRepository
    config: AppConfig
    calendar: TradingCalendar
    source_id: str
    latest: date
    index_days: set[date]

    def check(self, item: SymbolQuality, actions: Sequence[CorporateAction]) -> list[QualityIssue]:
        """Mọi vấn đề của một mã; ghi lý do bỏ qua vào `item`."""
        symbol = item.symbol
        bars = self.repository.load_bars(symbol)
        if bars.empty:
            item.skipped, item.status = [NO_DATA], "skipped"
            return []
        quality = self.config.quality
        history_start = self.config.analysis.history_start
        instrument = Instrument.model_validate(
            next(i for i in self.config.universe.symbols if i.symbol == symbol).model_dump()
        )
        dates = list(bars["date"].dt.date)
        real = list(bars.loc[~bars["derived"], "date"].dt.date)
        adjusted = list(
            self.repository.load_source_adjusted(symbol, self.source_id)["date"].dt.date
        )
        short = insufficient_history(
            bars, min_sessions=quality.min_history_sessions, history_start=history_start
        )
        issues = [
            *check_bars(bars),
            *missing_days(symbol, dates, self.calendar),
            *extra_days(symbol, dates, self.calendar),
            *stale(symbol, dates, latest_session=self.latest),
            *file_date_gaps(symbol, raw=real, adjusted=adjusted, index=self.index_days),
            *price_jumps(
                bars,
                band=self.config.market_rules.exchanges[instrument.exchange].price_band,
                tolerance=quality.price_jump_tolerance,
                event_dates=[a.ex_date for a in actions],
            ),
            *zero_volume(bars, max_streak=quality.max_zero_volume_streak),
            *short,
            *_derived(symbol, bars.loc[bars["derived"], "date"].dt.date),
            *_inferred(actions, first=min(dates), last=max(dates)),
        ]
        item.skipped = list(
            data_skip_reasons(
                instrument,
                dates,
                as_of=self.latest if instrument.suspended_from else max(dates),
                min_history_sessions=quality.min_history_sessions,
                history_start=history_start,
            )
        )
        if short:
            item.status = "skipped"
        return issues


def _derived(symbol: str, days: Sequence[date]) -> list[QualityIssue]:
    return [
        QualityIssue(
            symbol=symbol,
            date=day,
            rule="Q_DERIVED",
            severity="INFO",
            message="Giá quy đổi từ file giá điều chỉnh, không phải giá gốc",
        )
        for day in days
    ]


def _inferred(actions: Sequence[CorporateAction], *, first: date, last: date) -> list[QualityIssue]:
    return [
        QualityIssue(
            symbol=action.symbol,
            date=action.ex_date,
            rule="Q_INFERRED_ACTION",
            severity="INFO",
            value=f"{action.factor:.6f}",
            message="Sự kiện suy ra từ giá điều chỉnh của CafeF, chưa xác minh",
        )
        for action in actions
        if action.type == "inferred" and first <= action.ex_date <= last
    ]


def run_quality(
    sources: ActionSources,
    *,
    repository: QualityRunRepository,
    config: AppConfig,
    calendar: TradingCalendar,
    clock: Clock,
    reports_dir: Path,
    symbols: Sequence[str] | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    trigger: Trigger = "manual",
) -> QualityResult:
    """Kiểm tra mọi quy tắc cho từng mã, lưu vấn đề, ghi báo cáo và nhật ký chạy."""
    selected = selected_symbols(config, symbols)
    if date_from is not None and date_to is not None and date_from > date_to:
        raise ConfigError(f"--from {date_from} phải không sau --to {date_to}")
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
    latest = latest_session(clock, calendar, config)
    index_days = {
        code: list(repository.load_index_bars(code)["date"].dt.date)
        for code in config.universe.indices
    }
    checker = _Checker(
        repository=repository,
        config=config,
        calendar=calendar,
        source_id=sources.data_source.id,
        latest=latest,
        index_days={day for days in index_days.values() for day in days},
    )

    def save(issues: Sequence[QualityIssue]) -> None:
        repository.save_issues(
            [
                issue.model_copy(update={"run_id": run_id})
                for issue in issues
                if issue.rule in _WHOLE_SERIES
                or (
                    (date_from is None or issue.date >= date_from)
                    and (date_to is None or issue.date <= date_to)
                )
            ]
        )

    items = []
    for loaded_item in loaded.symbols:
        item = SymbolQuality(loaded_item.symbol, error=loaded_item.error)
        items.append(item)
        if item.error is not None:
            continue
        with run_context.scope(symbol=item.symbol):
            try:
                save(checker.check(item, loaded_item.actions))
            except Exception as error:  # cô lập lỗi theo mã
                logger.exception("không kiểm tra được mã", extra={"event": "quality_failed"})
                item.error = str(error)
    for code, days in index_days.items():
        save(index_vs_calendar(code, days, calendar))

    issues = repository.load_issues(run_id=run_id)
    counts = Counter((i.symbol, i.rule) for i in issues)

    def of(name: str) -> dict[str, int]:
        return {rule: count for (symbol, rule), count in sorted(counts.items()) if symbol == name}

    for item, loaded_item in zip(items, loaded.symbols, strict=True):
        item.issues = of(item.symbol)
        if item.error is not None:
            item.status = "failed"
        repository.save_run(
            RunRecord(
                run_id=run_id,
                step="quality",
                symbol=item.symbol,
                target_session=latest,
                trigger=trigger,
                status=item.status,
                started_at=started_at,
                finished_at=clock.now(),
                message=item.error or "; ".join(item.skipped) or None,
                actions_hash=loaded_item.actions_hash,
            )
        )

    path = reports_dir / "quality" / f"{run_id}.md"
    write_quality_report(
        path,
        run_id=run_id,
        created_at=started_at,
        latest_session=latest,
        date_from=date_from,
        date_to=date_to,
        symbols=selected,
        issues=issues,
        skipped={item.symbol: item.skipped for item in items if item.skipped},
        errors={item.symbol: item.error for item in items if item.error is not None},
        warnings=loaded.warnings,
    )
    indices = {code: of(code) for code in index_days}
    return QualityResult(run_id, path, items, indices, loaded.warnings)
