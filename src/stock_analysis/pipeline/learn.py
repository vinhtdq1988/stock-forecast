"""Bước `learn`: tái học tại mốc gần nhất và để lại ứng viên chờ duyệt (FR-034, FR-035).

Mốc `T` lấy từ `TrainingSchedule` như backtest; lỡ đúng ngày mốc thì phiên sau học bù với cùng `T`.
Bước này chỉ chuẩn bị dữ liệu và lưu kết quả; chọn mẫu, học và rào chắn nằm trong
`backtest/refit.py`. Quy tắc ở `contracts/learning.md`.
"""

import hashlib
import logging
from bisect import bisect_right
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta
from typing import Literal

import pandas as pd

from stock_analysis.backtest.engine import (
    SIGNAL_COLUMNS,
    EngineSettings,
    engine_settings,
    resolve_workers,
    run_signals,
    train_schedule,
    with_extra,
    with_models,
)
from stock_analysis.backtest.holdout import SymbolData, cut_data, cut_table
from stock_analysis.backtest.label_series import symbol_label_codes
from stock_analysis.backtest.ml_training import TrainedModels
from stock_analysis.backtest.refit import (
    META_GUARD,
    MODEL_GUARD,
    RefitOutcome,
    RefitResult,
    known_until,
    refit,
)
from stock_analysis.backtest.training import CLASSES, TrainingSchedule
from stock_analysis.backtest.windows import EvaluationWindow, evaluation_windows
from stock_analysis.config.schema import AppConfig
from stock_analysis.core.calendar import TradingCalendar
from stock_analysis.core.errors import ConfigError, StockAnalysisError
from stock_analysis.core.extra_data import ExtraData
from stock_analysis.core.fingerprint import data_fingerprint
from stock_analysis.core.forecasting import ForecastModel, aggregator_regimes
from stock_analysis.core.learned import (
    SYSTEM_ACTOR,
    LearnedState,
    MonitorEvent,
    StateEvent,
    StateEventKind,
    active_state,
    state_statuses,
)
from stock_analysis.core.models import ForecastRole, Instrument
from stock_analysis.core.ports import CachedSignals, Clock, LearnRepository, SignalCache
from stock_analysis.core.regime import RegimeHistory
from stock_analysis.pipeline.analyze import AnalysisSetup
from stock_analysis.pipeline.backtest_extras import locked_spans
from stock_analysis.pipeline.extra_data import load_extra
from stock_analysis.pipeline.safe_mode import in_safe_mode, safe_mode_enabled

logger = logging.getLogger(__name__)

STEP = "learn"
# Trước spec 003, `refit_rejected` dùng chung đối tượng này; nay mỗi mô hình một đối tượng là mã của
# nó. Cảnh báo cũ còn mở được đóng ở lần tái học kế tiếp của champion.
OLD_REJECTED_SUBJECT = "refit"
_TAIL = "sau-cua-so-cuoi"
_COLUMNS = [name for name in SIGNAL_COLUMNS if name != "fwd_return"]
LearnOutcome = Literal[RefitOutcome, "not_due"]


@dataclass(frozen=True)
class LearnResult:
    """Kết quả một lần tái học; `result` trống khi chưa đến mốc."""

    outcome: LearnOutcome
    cutoff: date | None
    message: str
    result: RefitResult | None = None


def _usable_windows(windows: Sequence[EvaluationWindow], cutoff: date) -> list[EvaluationWindow]:
    """Các cửa sổ không khóa, cắt tại `cutoff`, thêm đoạn sau cửa sổ cuối cùng của cấu hình."""
    found = [
        replace(window, end=min(window.end, cutoff))
        for window in windows
        if window.status != "locked" and window.start <= cutoff
    ]
    last = windows[-1].end
    if last < cutoff:
        found.append(EvaluationWindow(_TAIL, last + timedelta(days=1), cutoff, 0, "reusable"))
    return found


def _spans(windows: Sequence[EvaluationWindow], until: date) -> tuple[tuple[str, str], ...]:
    return tuple(
        (window.start.isoformat(), min(window.end, until).isoformat())
        for window in windows
        if window.start <= until
    )


def _fingerprint(
    data: SymbolData,
    index_bars: pd.DataFrame,
    start: date,
    until: date,
    extra: ExtraData | None = None,
) -> str:
    return data_fingerprint(
        extra=extra,
        bars=data.bars.assign(symbol=data.instrument.symbol),
        actions=data.actions,
        index_bars=index_bars,
        history_start=start,
        as_of=until,
    )


def _cached(
    cache: SignalCache,
    data: SymbolData,
    settings: EngineSettings,
    structure: str,
    fingerprint: Callable[[SymbolData, date], str],
) -> CachedSignals | None:
    """Bản đệm còn dùng được: cùng cấu trúc, cùng khoảng ngày, và dữ liệu quá khứ chưa đổi."""
    found = cache.load(data.instrument.symbol)
    if (
        found is None
        or found.structure != structure
        or found.until > settings.cutoff
        or found.spans != _spans(settings.windows, found.until)
        or found.fingerprint != fingerprint(data, found.until)
    ):
        return None
    return found


def collect_signals(
    model_factory: Callable[[], ForecastModel],
    data: Sequence[SymbolData],
    *,
    index_bars: pd.DataFrame,
    calendar: TradingCalendar,
    settings: EngineSettings,
    cache: SignalCache,
    structure: str,
    workers: int,
    shared: bool = False,
    extra: Mapping[str, ExtraData] | None = None,
) -> pd.DataFrame:
    """Tín hiệu của mọi mã trong các cửa sổ, chỉ tính phần chưa có trong bộ đệm.

    `extra` là dữ liệu bổ sung mà `model_factory` đã mang theo; ở đây chỉ dùng cho dấu vân tay.

    `shared` là có phương pháp học chung mọi mã: giá của mã này đổi thì tín hiệu mã khác cũng đổi,
    nên dấu vân tay của mỗi mã gồm dữ liệu của mọi mã.
    """
    prints: dict[tuple[str, date], str] = {}

    def own_print(item: SymbolData, until: date) -> str:
        key = item.instrument.symbol, until
        if key not in prints:
            own = None if extra is None else extra.get(item.instrument.symbol)
            prints[key] = _fingerprint(item, index_bars, settings.history_start, until, own)
        return prints[key]

    def fingerprint(item: SymbolData, until: date) -> str:
        if not shared:
            return own_print(item, until)
        everyone = sorted(f"{one.instrument.symbol}:{own_print(one, until)}" for one in data)
        return hashlib.sha256("\n".join(everyone).encode()).hexdigest()

    kept = {
        item.instrument.symbol: _cached(cache, item, settings, structure, fingerprint)
        for item in data
    }
    groups: dict[date | None, list[SymbolData]] = {}
    for item in data:
        found = kept[item.instrument.symbol]
        groups.setdefault(found.until if found else None, []).append(item)

    fresh: dict[str, pd.DataFrame] = {}
    for until, items in groups.items():
        windows = [
            window
            if until is None or window.start > until
            # Phần đầu cửa sổ đã có trong đệm.
            else replace(window, start=until + timedelta(days=1))
            for window in settings.windows
            if until is None or window.end > until
        ]
        if not windows:
            continue
        done = run_signals(
            model_factory,
            items,
            index_bars=index_bars,
            calendar=calendar,
            settings=replace(settings, windows=tuple(windows)),
            workers=workers,
        )
        failed = [f"{item.symbol}: {item.error}" for item in done.outcomes if item.error]
        if failed:
            raise StockAnalysisError(f"Không tính được tín hiệu. {'; '.join(failed)}", step=STEP)
        for symbol, part in done.signals.groupby("symbol"):
            fresh[str(symbol)] = part[_COLUMNS]

    tables = []
    for item in data:
        symbol = item.instrument.symbol
        found = kept[symbol]
        parts = [
            part
            for part in (found.signals if found else None, fresh.get(symbol))
            if part is not None and not part.empty
        ]
        table = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(columns=_COLUMNS)
        tables.append(table)
        if found is None or found.until < settings.cutoff:
            cache.save(
                symbol,
                CachedSignals(
                    structure=structure,
                    spans=_spans(settings.windows, settings.cutoff),
                    until=settings.cutoff,
                    fingerprint=fingerprint(item, settings.cutoff),
                    signals=table,
                ),
            )
    return pd.concat(tables, ignore_index=True)


def _flagged(repository: LearnRepository) -> dict[tuple[str, str, date], str]:
    """Trạng thái của các dự báo có kết quả “nghi vấn” hoặc “không chấm được”."""
    problems = {
        outcome.forecast_id: outcome.status
        for outcome in repository.load_outcomes()
        if outcome.status != "ok"
    }
    if not problems:
        return {}
    return {
        (forecast.symbol, forecast.horizon, forecast.as_of_date): problems[forecast.forecast_id]
        for forecast in repository.load_forecasts()
        if forecast.forecast_id in problems
    }


def _labels(
    setup: AnalysisSetup,
    data: Sequence[SymbolData],
    signals: pd.DataFrame,
    *,
    calendar: TradingCalendar,
    settings: EngineSettings,
    flagged: dict[tuple[str, str, date], str],
) -> pd.DataFrame:
    """Nhãn của mọi (mã, khung, ngày) có tín hiệu, tính từ dữ liệu đến mốc học."""
    rows = []
    keys = signals[["symbol", "horizon", "as_of_date"]].drop_duplicates()
    for item in data:
        symbol = item.instrument.symbol
        history = item.bars[item.bars["date"] >= pd.Timestamp(settings.history_start)]
        own = keys[keys["symbol"] == symbol]
        if own.empty:
            continue
        series = symbol_label_codes(
            history,
            item.actions,
            symbol=symbol,
            cutoff=settings.cutoff,
            history_start=settings.history_start,
            labels=setup.model.labels,
            indicators=setup.model.indicators,
            calendar=calendar,
        )
        positions = {day: number for number, day in enumerate(series.sessions)}
        for horizon, value in zip(own["horizon"], own["as_of_date"], strict=True):
            day = pd.Timestamp(value).date()
            position = positions[day]
            target = position + setup.model.labels.horizons[horizon]
            code = int(series.codes[horizon][position])
            rows.append(
                {
                    "symbol": symbol,
                    "horizon": horizon,
                    "as_of_date": day,
                    "target_date": (
                        series.sessions[target] if target < len(series.sessions) else None
                    ),
                    "actual": CLASSES[code] if code >= 0 else None,
                    "status": flagged.get((symbol, horizon, day), "ok"),
                }
            )
    columns = ["symbol", "horizon", "as_of_date", "target_date", "actual", "status"]
    return pd.DataFrame(rows, columns=columns)


def _events(
    result: RefitResult,
    state: LearnedState,
    known: Sequence[StateEvent],
    specs: dict[str, str],
    *,
    apply: bool,
    now: datetime,
) -> list[StateEvent]:
    """Sự kiện của ứng viên mới, gồm cả việc thay bản chờ cũ và bản đang dùng."""

    def event(state_id: str, kind: StateEventKind, note: str) -> StateEvent:
        return StateEvent(state_id=state_id, kind=kind, actor=SYSTEM_ACTOR, at=now, note=note)

    found = [event(state.state_id, "created", f"Mốc học {state.cutoff}")]
    if result.outcome == "rejected":
        return [*found, event(state.state_id, "rejected", result.detail)]
    replaced = ("pending", "active") if apply else ("pending",)
    if apply:
        found.append(event(state.state_id, "approved", "Tự áp dụng (learning.auto_apply)"))
    found += [
        event(name, "superseded", f"Có ứng viên mới {state.state_id}")
        for name, status in state_statuses(known).items()
        if status in replaced and specs.get(name) == state.model_spec_version
    ]
    return found


@dataclass(frozen=True)
class DevelopmentData:
    """Dữ liệu được phép dùng đến `cutoff`: cửa sổ đánh giá, giá đã cắt và tín hiệu ngoài cửa sổ
    khóa."""

    cutoff: date
    windows: Sequence[EvaluationWindow]
    settings: EngineSettings
    data: Sequence[SymbolData]
    signals: pd.DataFrame
    trained: TrainedModels | None = None
    # Chế độ thị trường từng phiên, chỉ có khi cách tổng hợp cần.
    regimes: RegimeHistory | None = None


def latest_cutoff(
    config: AppConfig, calendar: TradingCalendar, session: date
) -> tuple[list[date], date | None]:
    """Mọi phiên đến `session` và mốc học gần nhất; mốc trống khi chưa đến mốc đầu tiên."""
    history_start = max(config.analysis.history_start, calendar.valid_from)
    sessions = calendar.trading_days(history_start, min(session, calendar.valid_through))
    anchor = config.backtest.test_windows.first
    if not sessions or sessions[-1] < anchor:
        return sessions, None
    schedule = TrainingSchedule(sessions, anchor=anchor, refit_every=config.learning.refit_every)
    return sessions, sessions[schedule.refit_position(sessions[-1])]


def development_data(
    setup: AnalysisSetup,
    *,
    repository: LearnRepository,
    calendar: TradingCalendar,
    cache: SignalCache,
    model_factory: Callable[[], ForecastModel],
    cutoff: date,
) -> DevelopmentData:
    """Đọc dữ liệu đến `cutoff` và tính tín hiệu của các cửa sổ không khóa (qua bộ đệm).

    Tái học và hiệu chỉnh ngưỡng drift cùng dùng hàm này nên dùng chung một bộ đệm.
    """
    config = setup.config
    windows = evaluation_windows(
        config.backtest.test_windows,
        calendar=calendar,
        opened=[usage.window_id for usage in repository.list_holdout_usage()],
    )
    settings = replace(
        engine_settings(config, _usable_windows(windows, cutoff), locked=locked_spans(windows)),
        cutoff=cutoff,
    )
    data = [
        cut_data(
            SymbolData(
                instrument=Instrument.model_validate(item.model_dump()),
                bars=repository.load_bars(item.symbol),
                actions=tuple(repository.load_actions(item.symbol)),
            ),
            cutoff,
        )
        for item in config.universe.symbols
    ]
    index_bars = cut_table(repository.load_index_bars(setup.index_code), cutoff)
    # Huấn luyện một lần trên mọi mã, vì `collect_signals` chạy từng nhóm mã.
    trained = train_schedule(
        setup.model, data, index_bars=index_bars, calendar=calendar, settings=settings
    )
    extra = None
    if setup.model.needs_extra_data:
        extra = load_extra(repository, [item.instrument.symbol for item in data], cutoff)
        model_factory = with_extra(model_factory, extra)
    signals = collect_signals(
        model_factory if trained is None else with_models(model_factory, trained),
        data,
        index_bars=index_bars,
        calendar=calendar,
        settings=settings,
        cache=cache,
        structure=setup.version.model_spec_version,
        workers=resolve_workers(config.backtest.workers, len(data)),
        shared=trained is not None,
        extra=extra,
    )
    regimes = aggregator_regimes(setup.model.aggregator, index_bars, settings.history_start)
    return DevelopmentData(cutoff, windows, settings, data, signals, trained, regimes)


def _training_alert(
    repository: LearnRepository, spec: str, result: RefitResult, *, at: datetime
) -> None:
    """Mở cảnh báo khi một khung không học được mô hình; mọi khung học được thì tự đóng."""
    trained = [item for item in result.guards if item.name in (MODEL_GUARD, META_GUARD)]
    failed = [f"{item.horizon}: {item.detail}" for item in trained if item.status != "passed"]
    if failed:
        repository.raise_alert(
            "training_failed",
            spec,
            f"Không huấn luyện được mô hình của {spec}. {'; '.join(failed)}",
            at=at,
        )
    elif trained:
        repository.resolve_alerts("training_failed", [spec], at=at)


def run_learn(
    setup: AnalysisSetup,
    *,
    repository: LearnRepository,
    calendar: TradingCalendar,
    clock: Clock,
    cache: SignalCache,
    model_factory: Callable[[], ForecastModel],
    session: date,
    run_id: str,
    force: bool = False,
    dry_run: bool = False,
    role: ForecastRole = "champion",
) -> LearnResult:
    """Tái học tại mốc gần nhất không sau `session`.

    `role` là vai trò của mô hình này; mỗi mô hình có cảnh báo riêng theo mã của nó.

    `force` học lại dù mốc này đã học (`sa refit`). `dry_run` không ghi gì ngoài bộ đệm tín hiệu.
    """
    config = setup.config
    if not config.learning.enabled:
        raise ConfigError("Tự học đang tắt: đặt `learning.enabled: true` trong cấu hình trước")
    sessions, cutoff = latest_cutoff(config, calendar, session)
    if cutoff is None:
        anchor = config.backtest.test_windows.first
        return LearnResult("not_due", None, f"Chưa đến mốc học đầu tiên ({anchor})")
    spec = setup.version.model_spec_version
    key = f"{spec}:{cutoff}"
    if not force and any(e.key == key for e in repository.load_monitor_events("learn_checked")):
        following = calendar.add_sessions(cutoff, config.learning.refit_every)
        return LearnResult(
            "not_due", cutoff, f"Chưa đến mốc học mới: đã học mốc {cutoff}, mốc kế tiếp {following}"
        )

    found_data = development_data(
        setup,
        repository=repository,
        calendar=calendar,
        cache=cache,
        model_factory=model_factory,
        cutoff=cutoff,
    )
    signals, settings = found_data.signals, found_data.settings
    now = clock.now()
    states = repository.load_learned_states(model_spec_version=spec)
    events = repository.load_state_events()
    learned = sessions[: bisect_right(sessions, cutoff)]
    result = refit(
        signals,
        _labels(
            setup,
            found_data.data,
            signals,
            calendar=calendar,
            settings=settings,
            flagged=_flagged(repository),
        ),
        model_spec_version=spec,
        cutoff=cutoff,
        known_until=known_until(learned, cutoff, embargo=settings.embargo),
        locked=locked_spans(found_data.windows),
        parent=active_state(states, events, at=now, as_of=session, model_spec_version=spec),
        initial_weights=setup.model.weights,
        horizons=config.labels.horizons,
        aggregator=setup.model.aggregator,
        settings=setup.model.settings,
        learning=config.learning,
        run_id=run_id,
        code_version=setup.code_commit,
        created_at=now,
        known_fingerprints=[state.data_fingerprint for state in states],
        models=None if found_data.trained is None else found_data.trained.outcomes[cutoff],
        regimes=found_data.regimes,
        learned_at=(
            None
            if found_data.trained is None
            else found_data.trained.learned_at(pd.to_datetime(signals["as_of_date"]).dt.date)
        ),
        seed=config.backtest.seed,
    )
    message = f"Mốc {cutoff}: {result.detail}"
    if result.outcome == "candidate" and result.state is not None:
        message += f". Duyệt bằng: sa state approve {result.state.state_id} --note <lý do>"
    found = LearnResult(result.outcome, cutoff, message, result)
    if dry_run:
        return found

    if result.state is not None:
        # Trong safe mode vẫn tạo bản chờ nhưng không tự áp dụng (FR-037), kể cả ở tối vừa bật khi
        # safe mode chưa tới phiên áp dụng.
        safe = safe_mode_enabled(config) and in_safe_mode(repository.load_safe_mode_events())
        apply = config.learning.auto_apply and not safe
        specs = {state.state_id: state.model_spec_version for state in states}
        repository.save_learned_state(
            result.state, _events(result, result.state, events, specs, apply=apply, now=now)
        )
    if result.outcome == "rejected":
        repository.raise_alert(
            "refit_rejected",
            spec,
            f"Tái học {spec} tại mốc {cutoff} bị từ chối, giữ trạng thái cũ. {result.detail}",
            at=now,
        )
    elif result.outcome == "candidate":
        repository.resolve_alerts("refit_rejected", [spec], at=now)
    if role == "champion" and result.outcome in ("candidate", "rejected"):
        repository.resolve_alerts("refit_rejected", [OLD_REJECTED_SUBJECT], at=now)
    _training_alert(repository, spec, result, at=now)
    repository.save_monitor_events(
        [
            MonitorEvent(
                kind="learn_checked",
                key=key,
                session=session,
                payload={"cutoff": cutoff.isoformat(), "outcome": result.outcome},
                at=now,
            )
        ]
    )
    logger.info("tái học xong", extra={"event": "learn_done", "status": result.outcome})
    return found
