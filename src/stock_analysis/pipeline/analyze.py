"""Phân tích một ngày cho các mã và lưu tín hiệu, dự báo (F5.01, F6.02, F2.03).

Mỗi mã được xét điều kiện, phân tích và lưu riêng: lỗi của một mã không làm hỏng mã khác. Dữ
liệu mới nạp mà chưa qua `quality` và `adjust`, hoặc sự kiện vừa sửa, thì mã bị bỏ qua kèm lệnh
cần chạy.
"""

import logging
import uuid
from collections.abc import Sequence
from dataclasses import dataclass, field, replace
from datetime import date, datetime
from typing import Literal
from zoneinfo import ZoneInfo

import pandas as pd

from stock_analysis.config.schema import AppConfig, MarketRulesConfig
from stock_analysis.core import run_context
from stock_analysis.core.calendar import TradingCalendar
from stock_analysis.core.errors import ConfigError, StockAnalysisError
from stock_analysis.core.explain import ExplainTemplates, explain
from stock_analysis.core.extra_data import cut_extra
from stock_analysis.core.fingerprint import data_fingerprint
from stock_analysis.core.forecasting import (
    DayResult,
    ForecastModel,
    forecast_days,
    usable_without_learning,
)
from stock_analysis.core.learned import LearnedState, active_state
from stock_analysis.core.live import is_live_eligible
from stock_analysis.core.models import (
    LANGUAGES,
    ConfigVersion,
    Forecast,
    ForecastExplanation,
    ForecastRole,
    Instrument,
    Language,
    RunRecord,
    RunStatus,
    Signal,
    Trigger,
)
from stock_analysis.core.ports import AnalysisRepository, Clock, CorporateActionSource
from stock_analysis.core.quality.eligibility import StepRun, skip_reasons
from stock_analysis.core.quality.gate import gate_reasons
from stock_analysis.pipeline.actions import current_actions_hashes
from stock_analysis.pipeline.ingest import latest_session, selected_symbols
from stock_analysis.pipeline.safe_mode import fallback_state, safe_mode_in_effect

logger = logging.getLogger(__name__)

STEP = "analyze"
StepStatus = Literal["ok", "partial", "failed"]
# Bước nạp dữ liệu: dữ liệu sau lần chạy gần nhất của chúng là dữ liệu chưa kiểm tra.
_LOADING_STEPS = ("ingest", "reprocess")


@dataclass(frozen=True)
class AnalysisSetup:
    """Mô hình và phiên bản đã ghép sẵn, do `cli/composition.py` dựng."""

    model: ForecastModel
    # Cấu hình đang dùng; với `--analyzers` là bản đã tắt các phương pháp khác.
    config: AppConfig
    version: ConfigVersion
    code_commit: str
    code_dirty: bool
    index_code: str
    # Mẫu câu để sinh giải thích hai ngôn ngữ cùng lúc lưu dự báo (FR-012).
    templates: ExplainTemplates


@dataclass
class SymbolAnalysis:
    """Kết quả phân tích của một mã: tín hiệu, dự báo, lý do bỏ qua và lỗi."""

    symbol: str
    status: RunStatus = "ok"
    skip_reasons: tuple[str, ...] = ()
    # Lý do cổng chất lượng chặn mã (FR-024); khác `skip_reasons` ở chỗ dữ liệu đã kiểm tra rồi.
    blocked_reasons: tuple[str, ...] = ()
    analyzer_skips: dict[str, str] = field(default_factory=dict)
    analyzer_errors: dict[str, str] = field(default_factory=dict)
    signals: list[Signal] = field(default_factory=list)
    forecasts: list[Forecast] = field(default_factory=list)
    # Giải thích đã lưu, theo `forecast_id` rồi theo ngôn ngữ.
    explanations: dict[str, dict[Language, str]] = field(default_factory=dict)
    error: str | None = None


@dataclass
class AnalyzeResult:
    """Kết quả phân tích của mọi mã trong một ngày."""

    run_id: str
    as_of: date
    symbols: list[SymbolAnalysis]
    warnings: list[str] = field(default_factory=list)
    # Ngôn ngữ để in giải thích ra màn hình (`delivery.language`).
    language: Language = "vi"

    @property
    def status(self) -> StepStatus:
        """`failed` khi không mã nào có dự báo; `partial` khi có mã bỏ qua hoặc lỗi."""
        if not any(item.forecasts for item in self.symbols):
            return "failed"
        return "ok" if all(item.status == "ok" for item in self.symbols) else "partial"


def _target_day(
    as_of: date | None, *, clock: Clock, calendar: TradingCalendar, config: AppConfig
) -> date:
    latest = latest_session(clock, calendar, config)
    if as_of is None:
        return latest
    if not calendar.is_trading_day(as_of):
        raise ConfigError(f"Ngày {as_of} không phải ngày giao dịch")
    if as_of > latest:
        raise ConfigError(f"Ngày {as_of} chưa có dữ liệu cuối ngày; phiên gần nhất là {latest}")
    return as_of


def _model_for(model: ForecastModel, horizons: Sequence[str] | None) -> ForecastModel:
    if horizons is None:
        return model
    unknown = sorted(set(horizons) - set(model.labels.horizons))
    if unknown:
        valid = ", ".join(model.labels.horizons)
        raise ConfigError(f"Không có khung {', '.join(unknown)}. Các khung hợp lệ: {valid}")
    chosen = {name: count for name, count in model.labels.horizons.items() if name in horizons}
    return replace(model, labels=model.labels.model_copy(update={"horizons": chosen}))


def decision_time(
    as_of: date, *, now: datetime, calendar: TradingCalendar, market: MarketRulesConfig
) -> datetime:
    """`min(bây giờ, giờ mở cửa phiên kế tiếp)`: lúc dự báo của `as_of` phải chốt xong.

    Chạy bù nhờ đó không thấy trạng thái được duyệt, hay safe mode được bật, sau khi phiên kế tiếp
    đã mở cửa.
    """
    opening = datetime.combine(
        calendar.next_trading_day(as_of), market.open_time, tzinfo=ZoneInfo(market.timezone)
    )
    return min(now, opening)


def _learned_state(
    setup: AnalysisSetup,
    repository: AnalysisRepository,
    *,
    as_of: date,
    now: datetime,
    calendar: TradingCalendar,
) -> tuple[LearnedState | None, bool]:
    """Trạng thái học áp dụng cho `as_of` và safe mode có hiệu lực hay không.

    Trạng thái là `None` khi tự học tắt, chưa duyệt bản nào, hoặc safe mode không có bản dự phòng.
    """
    config, spec = setup.config, setup.version.model_spec_version
    if not config.learning.enabled:
        return None, False
    at = decision_time(as_of, now=now, calendar=calendar, market=config.market_rules)
    states = repository.load_learned_states(model_spec_version=spec)
    events = repository.load_state_events()
    entered = safe_mode_in_effect(repository, config, at=at, as_of=as_of)
    if entered is not None:
        spare = fallback_state(
            config, states, events, entered, as_of=as_of, model_spec_version=spec
        )
        return spare, True
    return active_state(states, events, at=at, as_of=as_of, model_spec_version=spec), False


@dataclass(frozen=True)
class _Analysis:
    """Những thứ dùng chung cho mọi mã của một lần chạy."""

    setup: AnalysisSetup
    model: ForecastModel
    repository: AnalysisRepository
    clock: Clock
    calendar: TradingCalendar
    run_id: str
    as_of: date
    actions_hashes: dict[str, str]
    index_bars: pd.DataFrame
    raw_files_until: pd.Timestamp
    safe_mode: bool = False
    role: ForecastRole = "champion"
    experiment_id: str | None = None

    def eligibility(self, instrument: Instrument, bars: pd.DataFrame) -> tuple[str, ...]:
        repository, symbol = self.repository, instrument.symbol
        loads = [
            run.finished_at
            for step in _LOADING_STEPS
            for run in repository.list_runs(step=step, symbol=symbol, status="ok")
            if run.finished_at is not None
        ]
        checks = []
        for step in ("quality", "adjust"):
            runs = repository.list_runs(step=step, symbol=symbol, status="ok")
            checks.append(StepRun(runs[-1].started_at, runs[-1].actions_hash) if runs else None)
        config = self.setup.config
        return skip_reasons(
            instrument=instrument,
            price_dates=list(bars["date"].dt.date),
            as_of=self.as_of,
            min_history_sessions=config.quality.min_history_sessions,
            history_start=config.analysis.history_start,
            last_ingest=max(loads, default=None),
            last_quality=checks[0],
            last_adjust=checks[1],
            actions_hash=self.actions_hashes[symbol],
        )

    def gate(self, symbol: str) -> tuple[str, ...]:
        """Lý do cổng chất lượng chặn mã, dựa trên lần `quality` gần nhất (FR-024)."""
        settings = self.setup.config.quality.gate
        if not settings.enabled:
            return ()
        runs = self.repository.list_runs(step="quality", symbol=symbol, status="ok")
        if not runs:
            return ()
        sessions = self.calendar.trading_days(
            self.calendar.add_sessions(self.as_of, -settings.lookback_sessions), self.as_of
        )
        issues = self.repository.load_issues(run_id=runs[-1].run_id, symbol=symbol)
        return tuple(gate_reasons(issues, sessions, self.as_of, settings))

    def analyze(self, item: SymbolAnalysis, instrument: Instrument) -> None:
        repository, config = self.repository, self.setup.config
        symbol = instrument.symbol
        bars = repository.load_bars(symbol)
        item.skip_reasons = self.eligibility(instrument, bars)
        if item.skip_reasons:
            item.status = "skipped"
            return
        # Cổng chỉ chạy khi dữ liệu đã được kiểm tra mới: `quality` cũ thì không đáng tin.
        item.blocked_reasons = self.gate(symbol)
        if item.blocked_reasons:
            item.status = "blocked"
            return
        actions = repository.load_actions(symbol)
        # Chỉ đọc khi phương pháp đang bật có dùng, để dấu vân tay của mô hình khác không đổi.
        extra = (
            cut_extra(repository.load_extra_data(symbol), self.as_of)
            if self.model.needs_extra_data
            else None
        )
        [day] = forecast_days(
            self.model if extra is None else replace(self.model, extra={symbol: extra}),
            instrument=instrument,
            bars=bars,
            actions=actions,
            index_bars=self.index_bars,
            days=[self.as_of],
            min_history_sessions=config.quality.min_history_sessions,
            history_start=config.analysis.history_start,
        )
        if day.skip_reasons:
            item.status, item.skip_reasons = "skipped", day.skip_reasons
            return
        item.analyzer_skips, item.analyzer_errors = day.skipped_analyzers, day.analyzer_errors
        input_hash = data_fingerprint(
            bars=bars,
            actions=actions,
            index_bars=self.index_bars,
            history_start=config.analysis.history_start,
            as_of=self.as_of,
            extra=extra,
        )
        signals, forecasts = self._with_provenance(day, input_hash)
        stored = self._explanations(signals, forecasts)
        # Giải thích đi cùng transaction với dự báo: lỗi thì không lưu cái nào, và mã không có dự
        # báo nào được báo là đã phân tích.
        repository.save_forecasts(
            self.run_id,
            signals,
            forecasts,
            [entry for entries in stored.values() for entry in entries],
        )
        item.signals, item.forecasts = signals, forecasts
        item.explanations = {
            forecast_id: {entry.lang: entry.text for entry in entries}
            for forecast_id, entries in stored.items()
        }
        if item.analyzer_errors:
            item.status = "failed"

    def _explanations(
        self, signals: Sequence[Signal], forecasts: Sequence[Forecast]
    ) -> dict[str, list[ForecastExplanation]]:
        """Giải thích của từng dự báo ở cả hai ngôn ngữ, sinh một lần và lưu nguyên văn."""
        setup = self.setup
        return {
            forecast.forecast_id or "": [
                ForecastExplanation(
                    forecast_id=forecast.forecast_id or "",
                    lang=lang,
                    text=explain(
                        forecast, signals, setup.templates, setup.config.explanation, lang
                    ),
                    template_version=setup.templates.version,
                )
                for lang in LANGUAGES
            ]
            for forecast in forecasts
        }

    def _with_provenance(
        self, day: DayResult, input_hash: str
    ) -> tuple[list[Signal], list[Forecast]]:
        """Cấp mã cho tín hiệu và dự báo, gắn phiên bản, dấu vân tay và dự báo thật."""
        setup, market = self.setup, self.setup.config.market_rules
        signals = [
            signal.model_copy(update={"signal_id": str(uuid.uuid4())}) for signal in day.signals
        ]
        created_at = self.clock.now()
        forecasts = []
        for forecast in day.forecasts:
            references = tuple(
                signal.signal_id or "" for signal in signals if signal.horizon == forecast.horizon
            )
            live = is_live_eligible(
                as_of=forecast.as_of_date,
                created_at=created_at,
                data_cutoff=forecast.data_cutoff,
                calendar=self.calendar,
                open_time=market.open_time,
                timezone=market.timezone,
            )
            forecasts.append(
                forecast.model_copy(
                    update={
                        "forecast_id": str(uuid.uuid4()),
                        "run_id": self.run_id,
                        "role": self.role,
                        "experiment_id": self.experiment_id,
                        "signals_ref": references,
                        "model_spec_version": setup.version.model_spec_version,
                        "config_version": setup.version.config_version,
                        "code_version": setup.code_commit,
                        "code_dirty": setup.code_dirty,
                        "input_hash": input_hash,
                        "raw_files_until": self.raw_files_until.to_pydatetime(),
                        "created_at": created_at,
                        "live_eligible": live,
                        "safe_mode": self.safe_mode,
                        # Dự báo ở safe mode luôn được coi là chưa chắc chắn (FR-037).
                        "uncertain": forecast.uncertain or self.safe_mode,
                    }
                )
            )
        return signals, forecasts


def _message(item: SymbolAnalysis) -> str | None:
    if item.error is not None:
        return item.error
    if item.skip_reasons:
        return "; ".join(item.skip_reasons)
    if item.blocked_reasons:
        return "Bị cổng chất lượng chặn: " + "; ".join(item.blocked_reasons)
    if item.analyzer_errors:
        return "; ".join(
            f"phương pháp {name} lỗi: {text}" for name, text in item.analyzer_errors.items()
        )
    return None


def _traceability_warnings(setup: AnalysisSetup, items: Sequence[SymbolAnalysis]) -> list[str]:
    """Cảnh báo khi dự báo thật được tạo từ code chưa commit (constitution V, SC-008).

    Dự báo bất biến nên vẫn được lưu; cờ `code_dirty` đã ghi cùng dự báo, còn cảnh báo giúp người
    chạy biết cần commit trước phiên kế tiếp.
    """
    live = sum(forecast.live_eligible for item in items for forecast in item.forecasts)
    if not setup.code_dirty or live == 0:
        return []
    return [
        f"code chưa commit, dự báo này không truy ngược được về đúng code đã chạy "
        f"({live} dự báo thật, commit gần nhất {setup.code_commit}). "
        "Hãy commit trước phiên kế tiếp."
    ]


def _extra_data_warnings(model: ForecastModel, items: Sequence[SymbolAnalysis]) -> list[str]:
    """Phương pháp cần dữ liệu bổ sung nhưng không cho tín hiệu ở mã nào thì nêu ra (FR-016)."""
    found = []
    for analyzer in model.analyzers:
        if getattr(analyzer, "needs_extra_data", False) is not True:
            continue
        silent = [
            item.symbol
            for item in items
            if item.forecasts and all(s.analyzer_id != analyzer.id for s in item.signals)
        ]
        if silent:
            found.append(
                f"phương pháp {analyzer.id} không có tín hiệu cho {', '.join(silent)}: "
                "thiếu dữ liệu bổ sung"
            )
    return found


def run_analyze(
    setup: AnalysisSetup,
    *,
    repository: AnalysisRepository,
    calendar: TradingCalendar,
    clock: Clock,
    manual: CorporateActionSource,
    symbols: Sequence[str] | None = None,
    as_of: date | None = None,
    horizons: Sequence[str] | None = None,
    trigger: Trigger = "manual",
    role: ForecastRole = "champion",
    experiment_id: str | None = None,
    step: str = STEP,
) -> AnalyzeResult:
    """Phân tích `as_of` (mặc định: phiên gần nhất) cho các mã và lưu kết quả.

    Challenger truyền `role`, `experiment_id` và `step` riêng, để dòng nhật ký của nó không ghi đè
    dòng `analyze` của champion trong cùng lần chạy.

    Ngày không phải ngày giao dịch, ngày chưa có dữ liệu cuối ngày hoặc khung không có trong
    cấu hình là `ConfigError`.
    """
    config = setup.config
    selected = selected_symbols(config, symbols)
    target = _target_day(as_of, clock=clock, calendar=calendar, config=config)
    started_at = clock.now()
    learned, safe = _learned_state(
        setup, repository, as_of=target, now=started_at, calendar=calendar
    )
    model = replace(_model_for(setup.model, horizons), learned=learned)
    if safe and learned is None:
        model = usable_without_learning(model)
    run_id = run_context.current().run_id or str(uuid.uuid4())

    raw_files = repository.load_raw_files()
    if not raw_files:
        raise StockAnalysisError("Chưa có file gốc nào, hãy chạy `sa ingest`", step="analyze")
    repository.save_config_version(setup.version)
    instruments = [Instrument.model_validate(i.model_dump()) for i in config.universe.symbols]
    repository.save_instruments(instruments)
    context = _Analysis(
        setup=setup,
        model=model,
        repository=repository,
        clock=clock,
        calendar=calendar,
        run_id=run_id,
        as_of=target,
        actions_hashes=current_actions_hashes(manual, config, selected),
        index_bars=repository.load_index_bars(setup.index_code),
        raw_files_until=max(pd.Timestamp(file.fetched_at) for file in raw_files),
        safe_mode=safe,
        role=role,
        experiment_id=experiment_id,
    )

    items = []
    for instrument in instruments:
        if instrument.symbol not in selected:
            continue
        item = SymbolAnalysis(instrument.symbol)
        items.append(item)
        with run_context.scope(symbol=item.symbol):
            try:
                context.analyze(item, instrument)
            except Exception as error:  # cô lập lỗi theo mã
                logger.exception("không phân tích được mã", extra={"event": "analyze_failed"})
                item.status, item.error = "failed", f"{type(error).__name__}: {error}"
        repository.save_run(
            RunRecord(
                run_id=run_id,
                step=step,
                symbol=item.symbol,
                target_session=target,
                trigger=trigger,
                status=item.status,
                started_at=started_at,
                finished_at=clock.now(),
                message=_message(item),
            )
        )
    return AnalyzeResult(
        run_id=run_id,
        as_of=target,
        symbols=items,
        warnings=[*_traceability_warnings(setup, items), *_extra_data_warnings(model, items)],
        language=config.delivery.language,
    )
