"""Chấm điểm mọi dự báo đã đáo hạn và lưu kết quả (F7.09, FR-001).

Mỗi mã được chấm và lưu riêng, nên lỗi của một mã không làm hỏng mã khác. Dự báo chưa đáo hạn
hoặc chưa có giá ngày đích không ghi gì và được liệt kê kèm lý do; lần chạy sau tự chấm. Chạy lại
cùng ngày không ghi thêm dòng nào. `rescore` chấm lại cả dự báo đã có kết quả, và chỉ ghi dòng
thay thế khi kết quả khác. Không cần `rescore`, kết quả hợp lệ cũng được chấm lại khi nguồn vừa sửa
giá trong khoảng chờ của nó, và mã đó có cảnh báo `data_revised` (FR-036).
"""

import logging
import uuid
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

import pandas as pd

from stock_analysis.backtest.baselines import BASELINES
from stock_analysis.backtest.forward import (
    Pending,
    PriceRevision,
    SymbolEvidence,
    outcome_changed,
    price_revisions,
    revisions_during,
    score_forecast,
    scoring_settings,
)
from stock_analysis.backtest.label_series import SymbolLabels
from stock_analysis.config.schema import LabelsConfig
from stock_analysis.core import run_context
from stock_analysis.core.calendar import TradingCalendar
from stock_analysis.core.errors import StockAnalysisError
from stock_analysis.core.models import (
    Forecast,
    ForecastOutcome,
    ForecastRole,
    Instrument,
    OutcomeBatch,
    RunRecord,
    RunStatus,
    Trigger,
)
from stock_analysis.core.ports import Clock, EvaluationRepository
from stock_analysis.pipeline.analyze import AnalysisSetup
from stock_analysis.pipeline.ingest import selected_symbols
from stock_analysis.reporting.evaluation_report import (
    EvaluationReportData,
    FlaggedRow,
    PendingRow,
    SummaryRow,
    write_evaluation_report,
)

logger = logging.getLogger(__name__)

STEP = "evaluate"


@dataclass
class SymbolEvaluation:
    """Kết quả chấm điểm của một mã trong một lần chạy."""

    symbol: str
    status: RunStatus = "ok"
    scored: int = 0
    unevaluable: int = 0
    suspect: int = 0
    superseded: int = 0
    pending: list[Pending] = field(default_factory=list)
    flagged: list[FlaggedRow] = field(default_factory=list)
    error: str | None = None

    def message(self) -> str:
        if self.error is not None:
            return self.error
        return (
            f"đã chấm {self.scored}, chờ dữ liệu {len(self.pending)}, "
            f"không chấm được {self.unevaluable}, nghi vấn {self.suspect}, "
            f"thay thế {self.superseded}"
        )


@dataclass
class EvaluateResult:
    """Kết quả chấm điểm của mọi mã. `report_path` trống khi không ghi được báo cáo."""

    run_id: str
    data_day: date
    symbols: list[SymbolEvaluation]
    report_path: Path | None = None
    warnings: list[str] = field(default_factory=list)

    @property
    def scored(self) -> int:
        return sum(item.scored for item in self.symbols)

    @property
    def pending(self) -> int:
        return sum(len(item.pending) for item in self.symbols)

    @property
    def unevaluable(self) -> int:
        return sum(item.unevaluable for item in self.symbols)

    @property
    def suspect(self) -> int:
        return sum(item.suspect for item in self.symbols)

    @property
    def superseded(self) -> int:
        return sum(item.superseded for item in self.symbols)

    @property
    def failed(self) -> list[SymbolEvaluation]:
        return [item for item in self.symbols if item.status == "failed"]


@dataclass(frozen=True)
class _Run:
    """Những thứ dùng chung cho mọi mã của một lần chạy."""

    setup: AnalysisSetup
    repository: EvaluationRepository
    calendar: TradingCalendar
    run_id: str
    data_day: date
    started_at: datetime
    rescore: bool
    labels: dict[str, LabelsConfig] = field(default_factory=dict)

    def labels_of(self, config_version: str | None) -> LabelsConfig:
        """Cấu hình nhãn của bản chụp lúc dự báo, để đổi `labels.k` về sau không đổi baseline cũ."""
        key = config_version or ""
        if key not in self.labels:
            stored = self.repository.get_config_version(key)
            self.labels[key] = (
                self.setup.config.labels
                if stored is None
                else LabelsConfig.model_validate(stored.snapshot["labels"])
            )
        return self.labels[key]


def _latest_data_day(repository: EvaluationRepository, symbols: Sequence[str]) -> date:
    days = [
        bars["date"].max().date()
        for bars in (repository.load_bars(symbol) for symbol in symbols)
        if not bars.empty
    ]
    if not days:
        raise StockAnalysisError("Chưa có giá nào, hãy chạy `sa ingest`", step=STEP)
    return max(days)


def _evidence(
    repository: EvaluationRepository,
    instrument: Instrument,
    bars: pd.DataFrame,
    revisions: Sequence[PriceRevision],
) -> SymbolEvidence:
    symbol = instrument.symbol
    runs = repository.list_runs(step="quality", symbol=symbol, status="ok")
    issues = repository.load_issues(run_id=runs[-1].run_id, symbol=symbol) if runs else []
    return SymbolEvidence(
        instrument=instrument,
        bars=bars,
        actions=repository.load_actions(symbol),
        issues=issues,
        mismatches=repository.load_mismatches(symbol),
        revisions=revisions,
    )


def _candidates(
    run: _Run, symbol: str, revisions: Sequence[PriceRevision], role: ForecastRole
) -> tuple[list[Forecast], dict[str, ForecastOutcome], set[str]]:
    """Dự báo cần chấm, kết quả hiện hành của các dự báo chấm lại, và mã những dự báo phải chấm lại
    vì nguồn sửa giá."""
    repository = run.repository
    forecasts = repository.forecasts_without_outcome(symbol=symbol, role=role)
    if not run.rescore and not revisions:
        return forecasts, {}, set()
    current = {o.forecast_id: o for o in repository.load_outcomes(role=role)}
    stored = repository.load_forecasts(symbol=symbol, role=role)
    scored = [f for f in stored if f.forecast_id in current]
    # Kết quả đã là “nghi vấn” thì không cần chấm lại: nó đã ra khỏi thống kê chính.
    revised = {
        f.forecast_id or ""
        for f in scored
        for outcome in (current[f.forecast_id or ""],)
        if outcome.status == "ok"
        and outcome.target_date is not None
        and revisions_during(f, outcome.target_date, revisions)
    }
    forecasts += [f for f in scored if run.rescore or f.forecast_id in revised]
    return forecasts, current, revised


def _evaluate_symbol(
    run: _Run, item: SymbolEvaluation, instrument: Instrument, role: ForecastRole = "champion"
) -> None:
    """Chấm các dự báo của một vai trò. Chỉ champion mở cảnh báo `data_revised`."""
    repository, setup = run.repository, run.setup
    symbol = instrument.symbol
    bars = repository.load_bars(symbol)
    revisions = price_revisions(
        repository.load_bar_history(symbol),
        bars,
        tolerance=setup.config.evaluation.revision_tolerance,
    )
    forecasts, current, revised = _candidates(run, symbol, revisions, role)
    if not forecasts:
        return
    evidence = _evidence(repository, instrument, bars, revisions)
    signals = {s.signal_id: s for s in repository.load_signals(symbol=instrument.symbol)}
    cache: dict[tuple[str, date, str], SymbolLabels] = {}
    batches: list[OutcomeBatch] = []
    pending: list[Pending] = []
    replaced = 0
    for forecast in forecasts:
        found = score_forecast(
            forecast,
            [signals[i] for i in forecast.signals_ref if i in signals],
            evidence,
            settings=scoring_settings(setup.config, run.labels_of(forecast.config_version)),
            calendar=run.calendar,
            indicators=setup.model.indicators,
            data_day=run.data_day,
            run_id=run.run_id,
            code_version=setup.code_commit,
            code_dirty=setup.code_dirty,
            evaluated_at=run.started_at,
            cache=cache,
        )
        if isinstance(found, Pending):
            pending.append(found)
            continue
        outcome = found.outcome.model_copy(update={"outcome_id": str(uuid.uuid4())})
        previous = current.get(forecast.forecast_id or "")
        if previous is not None:
            if not outcome_changed(previous, outcome):
                continue
            outcome = outcome.model_copy(update={"supersedes": previous.outcome_id})
            replaced += 1
        batches.append(found.model_copy(update={"outcome": outcome}))

    # Ghi cả mã trong một transaction; chỉ khi ghi xong mới cộng số liệu.
    repository.save_outcomes(batches)
    marked = [b for b in batches if b.outcome.supersedes and b.outcome.forecast_id in revised]
    if marked and role == "champion":
        repository.raise_alert(
            "data_revised",
            symbol,
            f"Nguồn đã sửa giá quá khứ của {symbol}: {len(marked)} kết quả đã chấm được thay bằng "
            "bản “nghi vấn” và không vào thống kê chính",
            at=run.started_at,
        )
    horizons = {f.forecast_id: f for f in forecasts}
    item.pending = pending
    item.superseded = replaced
    for batch in batches:
        outcome = batch.outcome
        if outcome.status != "ok":
            forecast = horizons[outcome.forecast_id]
            item.flagged.append(
                FlaggedRow(
                    forecast.symbol,
                    forecast.horizon,
                    forecast.as_of_date,
                    outcome.target_date,
                    outcome.status,
                    outcome.reason,
                )
            )
        if outcome.supersedes is not None:
            continue
        if outcome.status == "ok":
            item.scored += 1
        elif outcome.status == "unevaluable":
            item.unevaluable += 1
        else:
            item.suspect += 1


def _evaluate_challengers(run: _Run, instrument: Instrument) -> str | None:
    """Chấm dự báo challenger của mã, ngoài số tổng kết. Lỗi chỉ trả về lời cảnh báo."""
    try:
        _evaluate_symbol(run, SymbolEvaluation(instrument.symbol), instrument, "challenger")
    except Exception as error:  # challenger lỗi không được làm hỏng kết quả của champion
        logger.exception(
            "không chấm được dự báo challenger", extra={"event": "evaluate_challenger_failed"}
        )
        return (
            f"{instrument.symbol}: không chấm được dự báo của challenger: "
            f"{type(error).__name__}: {error}"
        )
    return None


def _summary(
    repository: EvaluationRepository, setup: AnalysisSetup, symbols: Sequence[str]
) -> list[SummaryRow]:
    """Thống kê chính theo (mã, khung) từ `scoring_outcomes`."""
    forecasts = {f.forecast_id: f for f in repository.scoring_forecasts()}
    hits: dict[tuple[str, str], list[float]] = defaultdict(list)
    briers: dict[tuple[str, str], list[float]] = defaultdict(list)
    base: dict[tuple[str, str], dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
    for outcome in repository.load_outcomes(scoring_only=True):
        forecast = forecasts.get(outcome.forecast_id)
        if forecast is None or forecast.symbol not in symbols or outcome.hit is None:
            continue
        key = (forecast.symbol, forecast.horizon)
        hits[key].append(float(outcome.hit))
        if outcome.brier is not None:
            briers[key].append(outcome.brier)
        for baseline in repository.load_baseline_outcomes(outcome.outcome_id or ""):
            if baseline.hit is not None:
                base[key][baseline.baseline].append(baseline.hit)

    def mean(values: list[float]) -> float | None:
        return sum(values) / len(values) if values else None

    return [
        SummaryRow(
            symbol,
            horizon,
            len(hits[symbol, horizon]),
            mean(hits[symbol, horizon]),
            mean(briers[symbol, horizon]),
            {name: mean(base[symbol, horizon][name]) for name in BASELINES},
        )
        for symbol in symbols
        for horizon in setup.config.labels.horizons
    ]


def run_evaluate(
    setup: AnalysisSetup,
    *,
    repository: EvaluationRepository,
    calendar: TradingCalendar,
    clock: Clock,
    reports_dir: Path,
    data_day: date | None = None,
    symbols: Sequence[str] | None = None,
    rescore: bool = False,
    trigger: Trigger = "manual",
) -> EvaluateResult:
    """Chấm mọi dự báo của `symbols` (mặc định: mọi mã) đã đáo hạn tại `data_day`.

    `data_day` mặc định là ngày có giá mới nhất. Ghi một dòng `evaluate` cho từng mã và báo cáo
    `evaluation/<run_id>.md`.
    """
    config = setup.config
    selected = selected_symbols(config, symbols)
    started_at = clock.now()
    run_id = run_context.current().run_id or str(uuid.uuid4())
    day = data_day or _latest_data_day(repository, selected)
    run = _Run(setup, repository, calendar, run_id, day, started_at, rescore)
    instruments = {
        i.symbol: Instrument.model_validate(i.model_dump()) for i in config.universe.symbols
    }

    items: list[SymbolEvaluation] = []
    problems: list[str] = []
    for symbol in selected:
        item = SymbolEvaluation(symbol)
        items.append(item)
        with run_context.scope(symbol=symbol):
            try:
                _evaluate_symbol(run, item, instruments[symbol])
            except Exception as error:  # cô lập lỗi theo mã
                logger.exception("không chấm điểm được mã", extra={"event": "evaluate_failed"})
                item.status, item.error = "failed", f"{type(error).__name__}: {error}"
            if problem := _evaluate_challengers(run, instruments[symbol]):
                problems.append(problem)
        repository.save_run(
            RunRecord(
                run_id=run_id,
                step=STEP,
                symbol=symbol,
                target_session=day,
                trigger=trigger,
                status=item.status,
                started_at=started_at,
                finished_at=clock.now(),
                message=item.message(),
            )
        )

    result = EvaluateResult(run_id, day, items, warnings=problems)
    if setup.code_dirty and result.scored:
        result.warnings.append(
            f"code chưa commit, {result.scored} kết quả chấm điểm không truy ngược được về đúng "
            f"code đã chạy (commit gần nhất {setup.code_commit}). Hãy commit trước lần chạy sau."
        )
    path = reports_dir / "evaluation" / f"{run_id}.md"
    try:
        write_evaluation_report(
            path,
            EvaluationReportData(
                run_id=run_id,
                created_at=started_at,
                data_day=day,
                scored=result.scored,
                superseded=result.superseded,
                summary=_summary(repository, setup, selected),
                flagged=[row for item in items for row in item.flagged],
                pending=[
                    PendingRow(p.symbol, p.horizon, p.as_of, p.reason)
                    for item in items
                    for p in item.pending
                ],
                errors={item.symbol: item.error for item in items if item.error is not None},
                warnings=result.warnings,
            ),
        )
        result.report_path = path
    except OSError as error:
        result.warnings.append(f"không ghi được báo cáo chấm điểm: {error}")
    return result
