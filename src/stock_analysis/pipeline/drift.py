"""Kiểm drift và việc nguồn sửa giá mỗi phiên, và đặt ngưỡng drift (FR-036, FR-037).

`run_drift` ghi số đo của phiên, mở cảnh báo khi có lần sửa giá mới và bật safe mode khi đủ điều
kiện. Cảnh báo `drift` và `safe_mode` do bước `monitor` suy ra từ các sự kiện đã ghi. `calibrate`
tính ngưỡng từ dữ liệu phát triển. Quy tắc ở `contracts/monitoring.md`.
"""

import logging
from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any

import pandas as pd

from stock_analysis.backtest.drift import (
    FORECAST_PREFIX,
    Measured,
    MetricReference,
    Observations,
    build_reference,
    feature_observations,
    forecast_observations,
    measure,
    signal_observations,
    trailing_streak,
    unlocked_spans,
)
from stock_analysis.backtest.forward import price_revisions
from stock_analysis.backtest.walk_forward_learning import replay_forecasts
from stock_analysis.config.schema import AppConfig
from stock_analysis.core.adjustment.series import adjust_series
from stock_analysis.core.calendar import TradingCalendar
from stock_analysis.core.errors import StockAnalysisError
from stock_analysis.core.forecasting import ForecastModel
from stock_analysis.core.learned import (
    SYSTEM_ACTOR,
    DriftReference,
    MonitorEvent,
    SafeModeEvent,
    active_state,
)
from stock_analysis.core.models import CorporateAction, Forecast
from stock_analysis.core.ports import AnalysisRepository, Clock, LearnRepository, SignalCache
from stock_analysis.pipeline.analyze import AnalysisSetup
from stock_analysis.pipeline.backtest_extras import locked_spans
from stock_analysis.pipeline.learn import development_data, latest_cutoff
from stock_analysis.pipeline.safe_mode import safe_mode_enabled, should_enter, trigger_keys

logger = logging.getLogger(__name__)

STEP = "drift"
# Số ngày được liệt kê trong một cảnh báo.
_DAYS_SHOWN = 5


@dataclass(frozen=True)
class Streak:
    """Chuỗi phiên vượt ngưỡng liên tiếp của một số đo, tính đến phiên đo gần nhất."""

    start: date
    count: int
    value: float | None
    limit: float | None


@dataclass(frozen=True)
class DriftResult:
    """Kết quả kiểm một phiên. `revisions` là khóa các lần nguồn sửa giá mới thấy."""

    session: date
    measures: dict[str, Measured]
    streaks: dict[str, Streak]
    revisions: tuple[str, ...]
    entered: bool

    @property
    def summary(self) -> str:
        over = sum(item.exceeded for item in self.measures.values())
        text = f"drift: {over}/{len(self.measures)} số đo vượt ngưỡng"
        if self.revisions:
            text += f", nguồn sửa giá {len(self.revisions)} phiên"
        return f"{text}, bật safe mode từ phiên kế tiếp" if self.entered else text


def _features(
    tables: Sequence[tuple[pd.DataFrame, Sequence[CorporateAction]]],
    spans: Sequence[tuple[date, date]],
) -> dict[str, pd.DataFrame]:
    """Đặc trưng tính riêng trong từng đoạn ngày, nên không đoạn nào nhìn sang đoạn khác."""
    parts = []
    for bars, actions in tables:
        for start, end in spans:
            part = bars[bars["date"] >= pd.Timestamp(start)]
            if (part["date"] <= pd.Timestamp(end)).any():
                own = [action for action in actions if action.ex_date > start]
                parts.append(adjust_series(part, own, as_of=end))
    return feature_observations(parts)


def _latest_forecasts(
    repository: AnalysisRepository, *, model_spec_version: str, first: date, last: date
) -> list[Forecast]:
    """Dự báo tạo sớm nhất của mỗi (mã, khung, ngày) trong khoảng, cùng cấu trúc mô hình."""
    found: dict[tuple[str, str, date], Forecast] = {}
    for forecast in repository.load_forecasts():
        if (
            forecast.model_spec_version == model_spec_version
            and first <= forecast.as_of_date <= last
        ):
            found.setdefault((forecast.symbol, forecast.horizon, forecast.as_of_date), forecast)
    return list(found.values())


def observe(
    repository: AnalysisRepository,
    config: AppConfig,
    *,
    model_spec_version: str,
    sessions: Sequence[date],
) -> dict[str, pd.DataFrame]:
    """Dữ liệu của mọi số đo trong các phiên `sessions`, từ giá và dự báo đã lưu."""
    first, last = sessions[0], sessions[-1]
    history = (config.analysis.history_start, last)
    features = _features(
        [
            (repository.load_bars(item.symbol), repository.load_actions(item.symbol))
            for item in config.universe.symbols
        ],
        [history],
    )
    found = {name: table[table["day"] >= first] for name, table in features.items()}
    forecasts = _latest_forecasts(
        repository, model_spec_version=model_spec_version, first=first, last=last
    )
    wanted = {name for forecast in forecasts for name in forecast.signals_ref}
    signals = [
        signal
        for day in sorted({forecast.as_of_date for forecast in forecasts})
        for signal in repository.load_signals(as_of=day)
        if signal.signal_id in wanted
    ]
    found |= signal_observations(
        pd.DataFrame(
            [
                {
                    "symbol": signal.symbol,
                    "horizon": signal.horizon,
                    "as_of_date": signal.as_of_date,
                    "analyzer_id": signal.analyzer_id,
                    "direction": signal.direction,
                    "strength": signal.strength,
                    "confidence": signal.confidence,
                }
                for signal in signals
            ]
        ),
        [item.id for item in config.analyzers if item.enabled],
    )
    found |= forecast_observations(
        pd.DataFrame(
            [
                {"horizon": f.horizon, "as_of_date": f.as_of_date, "label": f.label}
                for f in forecasts
            ]
        )
    )
    return found


def drift_streaks(events: Sequence[MonitorEvent]) -> dict[str, Streak]:
    """Chuỗi vượt ngưỡng của các số đo có mặt ở phiên đo gần nhất.

    Đo lại một phiên thì bản ghi sau thay bản ghi trước.
    """
    measures: dict[str, dict[date, MonitorEvent]] = {}
    for event in events:
        if event.kind == "measure":
            measures.setdefault(event.key, {})[event.session] = event
    if not measures:
        return {}
    latest = max(day for rows in measures.values() for day in rows)
    found = {}
    for name, rows in measures.items():
        days = sorted(rows)
        count = trailing_streak([bool(rows[day].payload.get("exceeded")) for day in days])
        if days[-1] == latest and count:
            payload = rows[latest].payload
            found[name] = Streak(days[-count], count, payload.get("value"), payload.get("limit"))
    return found


def _references(repository: AnalysisRepository, spec: str) -> dict[str, MetricReference]:
    stored = repository.latest_drift_reference(spec)
    if stored is None:
        return {}
    return {
        name: MetricReference.model_validate(item)
        for name, item in stored.payload["metrics"].items()
    }


def _new_revisions(
    repository: AnalysisRepository,
    config: AppConfig,
    *,
    seen: Collection[str],
    since: date,
    session: date,
    now: datetime,
) -> list[MonitorEvent]:
    """Các lần nguồn sửa giá từ ngày `since` mà hệ thống chưa từng ghi nhận."""
    found = []
    for item in config.universe.symbols:
        history = repository.load_bar_history(item.symbol)
        if history.empty:
            continue
        for change in price_revisions(
            history,
            repository.load_bars(item.symbol),
            tolerance=config.evaluation.revision_tolerance,
        ):
            key = f"data_revised:{item.symbol}:{change.day}:{change.replaced_at.isoformat()}"
            if key in seen or change.replaced_at.astimezone(now.tzinfo).date() < since:
                continue
            found.append(
                MonitorEvent(
                    kind="data_revised",
                    key=key,
                    session=session,
                    payload={
                        "symbol": item.symbol,
                        "date": change.day.isoformat(),
                        "old": change.old,
                        "new": change.new,
                    },
                    at=now,
                )
            )
    return found


def _raise_revisions(
    repository: AnalysisRepository, events: Sequence[MonitorEvent], *, now: datetime
) -> None:
    days: dict[str, list[str]] = {}
    for event in events:
        days.setdefault(event.payload["symbol"], []).append(event.payload["date"])
    for symbol, revised in days.items():
        more = f" và {len(revised) - _DAYS_SHOWN} phiên khác" if len(revised) > _DAYS_SHOWN else ""
        repository.raise_alert(
            "data_revised",
            symbol,
            f"Nguồn đã sửa giá quá khứ của {symbol}: {', '.join(revised[:_DAYS_SHOWN])}{more}",
            at=now,
        )


def run_drift(
    *,
    repository: AnalysisRepository,
    config: AppConfig,
    calendar: TradingCalendar,
    clock: Clock,
    session: date,
    current_version: str,
) -> DriftResult:
    """Đo drift của `session`, tìm lần nguồn sửa giá mới và bật safe mode nếu đủ điều kiện."""
    settings = config.monitoring.drift
    now = clock.now()
    start = max(config.analysis.history_start, calendar.valid_from)
    sessions = calendar.trading_days(start, session)
    if not sessions:
        raise StockAnalysisError(f"Không có phiên nào đến ngày {session}", step=STEP)
    references = _references(repository, current_version)
    observed = observe(
        repository,
        config,
        model_spec_version=current_version,
        sessions=sessions[-settings.window :],
    )
    measures = {
        name: done
        for name, table in observed.items()
        if (done := measure(table, references.get(name))) is not None
    }
    measured = [
        MonitorEvent(
            kind="measure",
            key=name,
            session=session,
            payload={
                "value": item.value,
                "limit": item.limit,
                "exceeded": item.exceeded,
                "sessions": item.sessions,
            },
            at=now,
        )
        for name, item in measures.items()
    ]
    streaks = drift_streaks([*repository.load_monitor_events("measure"), *measured])
    persistent = {
        name: item.start
        for name, item in streaks.items()
        if item.count >= settings.consecutive_sessions
    }
    anomalies = [
        name
        for name, item in measures.items()
        if item.exceeded and name.startswith(FORECAST_PREFIX)
    ]

    known = {
        event.key
        for kind in ("data_revised", "drift_anomaly")
        for event in repository.load_monitor_events(kind)
    }
    revised = _new_revisions(
        repository,
        config,
        seen=known,
        since=sessions[-settings.revision_lookback :][0],
        session=session,
        now=now,
    )
    revisions = tuple(event.key for event in revised)
    keys = trigger_keys(revisions=revisions, persistent=persistent, anomalies=anomalies)
    enter = should_enter(
        keys,
        seen=known,
        events=repository.load_safe_mode_events(),
        enabled=safe_mode_enabled(config),
    )
    fresh = tuple(key for key in keys if key not in known)
    if enter:
        reasons = []
        if revised:
            reasons.append(f"nguồn sửa giá quá khứ của {len(revised)} phiên")
        if len(fresh) > len(revisions):
            reasons.append("drift kéo dài kèm dự báo bất thường")
        repository.save_safe_mode_event(
            SafeModeEvent(
                kind="enter",
                actor=SYSTEM_ACTOR,
                reason="; ".join(reasons),
                effective_from=calendar.next_trading_day(session),
                keys=fresh,
                at=now,
            )
        )
        logger.warning("bật safe mode", extra={"event": "safe_mode_entered"})
    _raise_revisions(repository, revised, now=now)
    # Ghi khóa sau cùng: lỗi giữa chừng thì lần sau xét lại, không bỏ sót sự kiện.
    repository.save_monitor_events(
        [
            *measured,
            *revised,
            *(
                MonitorEvent(kind="drift_anomaly", key=key, session=session, at=now)
                for key in fresh
                if key not in revisions
            ),
        ]
    )
    return DriftResult(session, measures, streaks, revisions, enter)


def _development_observations(
    setup: AnalysisSetup,
    *,
    repository: LearnRepository,
    calendar: TradingCalendar,
    cache: SignalCache,
    model_factory: Callable[[], ForecastModel],
    cutoff: date,
    now: datetime,
) -> tuple[Observations, list[tuple[date, date]], str | None]:
    config, spec = setup.config, setup.version.model_spec_version
    found = development_data(
        setup,
        repository=repository,
        calendar=calendar,
        cache=cache,
        model_factory=model_factory,
        cutoff=cutoff,
    )
    start = max(config.analysis.history_start, calendar.valid_from)
    spans = unlocked_spans(start, cutoff, locked_spans(found.windows))
    observed = _features([(item.bars, item.actions) for item in found.data], spans)
    state = None
    if config.learning.enabled:
        state = active_state(
            repository.load_learned_states(model_spec_version=spec),
            repository.load_state_events(),
            at=now,
            as_of=now.date(),
            model_spec_version=spec,
        )
    if not found.signals.empty:
        observed |= signal_observations(
            found.signals, [item.id for item in config.analyzers if item.enabled]
        )
        observed |= forecast_observations(
            replay_forecasts(
                found.signals,
                state=state,
                initial_weights=setup.model.weights,
                aggregator=setup.model.aggregator,
                settings=setup.model.settings,
                regimes=found.regimes,
            )
        )
    return observed, spans, state.state_id if state else None


def calibrate(
    setup: AnalysisSetup,
    *,
    repository: LearnRepository,
    calendar: TradingCalendar,
    clock: Clock,
    cache: SignalCache,
    model_factory: Callable[[], ForecastModel],
    session: date,
    sequential: Mapping[str, Any] | None = None,
) -> DriftReference | None:
    """Đặt ngưỡng drift từ dữ liệu phát triển và lưu thành bản tham chiếu mới.

    `sequential` là ngưỡng cảnh báo suy giảm (`pipeline/degradation.py`), lưu cùng bản này.

    Trả `None` và không ghi gì khi chưa đủ dữ liệu cho số đo nào. Tham chiếu của nhãn dự báo dựng
    theo trạng thái học đang dùng, nên nên hiệu chỉnh lại sau khi duyệt trạng thái mới.
    """
    config = setup.config
    _, cutoff = latest_cutoff(config, calendar, session)
    if cutoff is None:
        return None
    now = clock.now()
    observed, spans, state_id = _development_observations(
        setup,
        repository=repository,
        calendar=calendar,
        cache=cache,
        model_factory=model_factory,
        cutoff=cutoff,
        now=now,
    )
    settings = config.monitoring.drift
    metrics = build_reference(observed, window=settings.window, quantile=settings.quantile)
    if not metrics:
        return None
    reference = DriftReference(
        model_spec_version=setup.version.model_spec_version,
        date_from=spans[0][0],
        date_to=spans[-1][1],
        payload={
            "window": settings.window,
            "quantile": settings.quantile,
            "learned_state_version": state_id,
            "metrics": {name: item.model_dump(mode="json") for name, item in metrics.items()},
            **({} if sequential is None else {"sequential": dict(sequential)}),
        },
        created_at=now,
    )
    repository.save_drift_reference(reference)
    return reference
