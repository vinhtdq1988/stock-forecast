"""Giám sát mô hình kém dần so với baseline, mỗi phiên một lần (spec 003, FR-018).

Mỗi khung có một chuỗi: trung bình theo ngày của (Brier của champion − Brier của baseline). Baseline
là baseline tốt nhất trong backtest tham chiếu và được cố định lúc hiệu chỉnh. `run_degradation` ghi
CUSUM của phiên vào `monitor_events`; bước `monitor` mở cảnh báo từ đó. CUSUM luôn được tính lại từ
đầu chuỗi, nên chạy lại một phiên cho cùng kết quả. Sau `sa alerts ack`, chuỗi bắt đầu lại từ ngày
kế tiếp ngày cuối đã được xem.
"""

import logging
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date
from typing import Any

import numpy as np
import pandas as pd

from stock_analysis.backtest.baselines import BASELINES
from stock_analysis.backtest.evaluate import ScoredFrame
from stock_analysis.backtest.metrics_probability import brier_rows
from stock_analysis.backtest.scorecard import live_frame
from stock_analysis.backtest.sequential import SequentialReference, build_sequential
from stock_analysis.config.schema import AppConfig
from stock_analysis.core.calendar import TradingCalendar
from stock_analysis.core.learned import SYSTEM_ACTOR, MonitorEvent, SafeModeEvent
from stock_analysis.core.models import Alert, AlertKind
from stock_analysis.core.ports import (
    AnalysisRepository,
    ArtifactStore,
    Clock,
    ScorecardRunRepository,
)
from stock_analysis.pipeline.safe_mode import safe_mode_enabled, should_enter
from stock_analysis.pipeline.scorecard import latest_backtest, operating_forecasts

logger = logging.getLogger(__name__)

KINDS: tuple[AlertKind, ...] = ("degradation", "degradation_warn")


@dataclass(frozen=True)
class DegradationMeasure:
    """CUSUM của một khung sau phiên này. `peak` là giá trị lớn nhất từ lúc chuỗi bắt đầu; `crossed`
    là ngày dự báo đầu tiên chạm ngưỡng; `last_day` là ngày dự báo cuối đã tính."""

    value: float
    peak: float
    limit: float
    sessions: int
    baseline: str
    crossed: date | None
    last_day: date | None

    @property
    def payload(self) -> dict[str, Any]:
        return {
            "value": self.value,
            "peak": self.peak,
            "limit": self.limit,
            "sessions": self.sessions,
            "baseline": self.baseline,
            "crossed": None if self.crossed is None else self.crossed.isoformat(),
            "last_day": None if self.last_day is None else self.last_day.isoformat(),
        }


@dataclass(frozen=True)
class DegradationResult:
    """Kết quả một phiên. `uncalibrated` là các khung chưa có ngưỡng."""

    session: date
    enabled: bool = True
    measures: dict[str, DegradationMeasure] = field(default_factory=dict)
    uncalibrated: tuple[str, ...] = ()
    entered: bool = False

    @property
    def summary(self) -> str:
        if not self.enabled:
            return "suy giảm: đang tắt"
        parts = [f"{name} {m.value:.2f}/{m.limit:.2f}" for name, m in self.measures.items()]
        if self.uncalibrated:
            parts.append(
                f"chưa đặt ngưỡng cho {', '.join(self.uncalibrated)}, chạy `sa monitor calibrate`"
            )
        if self.entered:
            parts.append("bật safe mode từ phiên kế tiếp")
        return f"suy giảm: {'; '.join(parts)}"


def subject_of(spec: str, horizon: str) -> str:
    """Đối tượng của cảnh báo, tách theo mô hình để champion mới không thừa hưởng cảnh báo cũ."""
    return f"{spec}:{horizon}"


def _baseline_brier(scored: ScoredFrame, baseline: str) -> np.ndarray:
    return brier_rows(scored.truth, scored.shares[baseline])


def daily_differences(table: pd.DataFrame, baseline: str) -> pd.Series:
    """Trung bình theo ngày của (Brier mô hình − Brier baseline), ngày cũ trước.

    `table` có các cột của `engine.COLUMNS`; dòng chưa có nhãn thật bị bỏ.
    """
    known = table[table["actual"].notna()].reset_index(drop=True)
    if known.empty:
        return pd.Series(dtype=float)
    scored = ScoredFrame(known)
    values = pd.Series(scored.brier - _baseline_brier(scored, baseline))
    return values.groupby(known["as_of_date"]).mean().sort_index()


def calibrate_degradation(
    config: AppConfig, *, repository: ScorecardRunRepository, artifacts: ArtifactStore, spec: str
) -> dict[str, Any] | None:
    """Baseline và ngưỡng của từng khung, từ lần backtest `ok` gần nhất của mô hình `spec`.

    Trả `None` khi tắt, chưa có backtest dùng được hoặc không khung nào đủ phiên.
    """
    settings = config.monitoring.sequential
    run = latest_backtest(repository, spec)
    if not settings.enabled or run is None:
        return None
    try:
        forecasts = operating_forecasts(artifacts, run)
    except Exception:  # file mất hoặc hỏng: như chưa có backtest
        logger.exception(
            "không đọc được dự báo của backtest", extra={"event": "degradation_backtest_unreadable"}
        )
        return None
    horizons: dict[str, Any] = {}
    for name, ahead in config.labels.horizons.items():
        own = forecasts[(forecasts["horizon"] == name) & forecasts["actual"].notna()]
        if own.empty:
            continue
        scored = ScoredFrame(own.reset_index(drop=True))
        baseline = min(BASELINES, key=lambda item: float(_baseline_brier(scored, item).mean()))
        series = daily_differences(own, baseline)
        reference = build_sequential(
            series.to_numpy(),
            # Mỗi khung là một chuỗi; chia đều tần suất báo động giả của cả hệ thống.
            target=settings.arl0_sessions * len(config.labels.horizons),
            block=config.backtest.bootstrap.block_multiple * ahead,
            seed=config.backtest.seed,
        )
        if reference is not None:
            horizons[name] = {
                "baseline": baseline,
                "date_from": series.index[0].isoformat(),
                "date_to": series.index[-1].isoformat(),
                "reference": reference.model_dump(mode="json"),
            }
    if not horizons:
        return None
    return {
        "backtest_run_id": run.run_id,
        "arl0_sessions": settings.arl0_sessions,
        "horizons": horizons,
    }


def _acknowledged(
    event: MonitorEvent, alerts: Sequence[Alert], kinds: Sequence[AlertKind] = KINDS
) -> bool:
    """Số đo này đã được người dùng xem: có cảnh báo của nó được đóng bằng `ack` sau lúc đo."""
    return any(
        alert.kind in kinds
        and alert.subject == event.key
        and alert.resolution == "ack"
        and alert.resolved_at is not None
        and alert.resolved_at >= event.at
        for alert in alerts
    )


def _reviewed_until(
    subject: str, events: Sequence[MonitorEvent], alerts: Sequence[Alert]
) -> date | None:
    """Ngày dự báo cuối đã được xem khi đóng cảnh báo; chuỗi mới chỉ tính các ngày sau đó."""
    days = [
        date.fromisoformat(event.payload["last_day"])
        for event in events
        if event.key == subject and event.payload["last_day"] and _acknowledged(event, alerts)
    ]
    return max(days, default=None)


def _measure(
    series: pd.Series, reference: SequentialReference, baseline: str, after: date | None
) -> DegradationMeasure:
    own = series if after is None else series[[day > after for day in series.index]]
    path = reference.path(own.to_numpy(dtype=float))
    over = np.flatnonzero(path >= reference.limit)
    return DegradationMeasure(
        value=float(path[-1]) if len(path) else 0.0,
        peak=float(path.max()) if len(path) else 0.0,
        limit=reference.limit,
        sessions=len(path),
        baseline=baseline,
        crossed=own.index[over[0]] if len(over) else None,
        last_day=own.index[-1] if len(path) else after,
    )


def run_degradation(
    *,
    repository: AnalysisRepository,
    config: AppConfig,
    calendar: TradingCalendar,
    clock: Clock,
    session: date,
    current_version: str,
) -> DegradationResult:
    """Tính CUSUM của champion đến `session`, ghi số đo và bật safe mode nếu được phép."""
    settings = config.monitoring.sequential
    if not settings.enabled:
        return DegradationResult(session, enabled=False)
    stored = repository.latest_drift_reference(current_version)
    calibrated: Mapping[str, Any] = (
        (stored.payload.get("sequential") or {}).get("horizons", {}) if stored else {}
    )
    missing = tuple(name for name in config.labels.horizons if name not in calibrated)
    rows = [
        row
        for row in repository.scoring_rows(model_spec_version=current_version)
        if (row.outcome.target_date or row.forecast.as_of_date) <= session
    ]
    frame = live_frame(rows)
    events = repository.load_monitor_events("sequential")
    alerts = repository.list_alerts(include_resolved=True)
    measures: dict[str, DegradationMeasure] = {}
    for name in config.labels.horizons:
        if name not in calibrated:
            continue
        item = calibrated[name]
        measures[name] = _measure(
            daily_differences(frame[frame["horizon"] == name], item["baseline"]),
            SequentialReference.model_validate(item["reference"]),
            item["baseline"],
            _reviewed_until(subject_of(current_version, name), events, alerts),
        )

    now = clock.now()
    keys = tuple(
        f"degradation:{subject_of(current_version, name)}:{item.crossed}"
        for name, item in measures.items()
        if item.crossed is not None
    )
    safe_events = repository.load_safe_mode_events()
    enter = should_enter(
        keys,
        seen={key for event in safe_events for key in event.keys},
        events=safe_events,
        enabled=settings.trigger_safe_mode and safe_mode_enabled(config),
    )
    if enter:
        repository.save_safe_mode_event(
            SafeModeEvent(
                kind="enter",
                actor=SYSTEM_ACTOR,
                reason="mô hình kém dần so với baseline",
                effective_from=calendar.next_trading_day(session),
                keys=keys,
                at=now,
            )
        )
        logger.warning("bật safe mode", extra={"event": "safe_mode_entered"})
    repository.save_monitor_events(
        [
            MonitorEvent(
                kind="sequential",
                key=subject_of(current_version, name),
                session=session,
                payload=item.payload,
                at=now,
            )
            for name, item in measures.items()
        ]
    )
    return DegradationResult(session, True, measures, missing, enter)


def latest_measures(events: Sequence[MonitorEvent], spec: str) -> dict[str, MonitorEvent]:
    """Số đo ghi sau cùng của từng khung của mô hình `spec`, theo tên khung."""
    prefix = subject_of(spec, "")
    return {
        event.key.removeprefix(prefix): event
        for event in events
        if event.kind == "sequential" and event.key.startswith(prefix)
    }


def open_measures(
    events: Sequence[MonitorEvent], alerts: Sequence[Alert], spec: str
) -> list[MonitorEvent]:
    """Các số đo đã chạm ít nhất nửa ngưỡng và chưa được người dùng xem."""
    return [
        event
        for _, event in sorted(latest_measures(events, spec).items())
        if event.payload["peak"] >= event.payload["limit"] / 2 and not _acknowledged(event, alerts)
    ]
