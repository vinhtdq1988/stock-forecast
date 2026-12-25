"""Đường tính toán chung từ giá gốc đến dự báo, cho một ngày hoặc nhiều ngày của một mã.

Chạy hằng ngày và backtest đều đi qua đây, nên một ngày cho cùng kết quả dù tính riêng hay
tính cả khoảng. File này không đọc kho dữ liệu và không kiểm tra dữ liệu đã qua `quality`,
`adjust` hay chưa; việc đó thuộc nơi gọi.
"""

import math
from collections.abc import Collection, Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date

import pandas as pd

from stock_analysis.aggregators.frame import build_forecast
from stock_analysis.aggregators.key_levels import merge_key_levels
from stock_analysis.config.schema import AggregatorConfig, LabelsConfig
from stock_analysis.core.analyzer import run_analyzers
from stock_analysis.core.context import AnalysisContext, IndicatorProvider
from stock_analysis.core.learned import LearnedState
from stock_analysis.core.models import CorporateAction, Forecast, Instrument, LabelRule, Signal
from stock_analysis.core.ports import Aggregator, Analyzer
from stock_analysis.core.quality.eligibility import data_skip_reasons
from stock_analysis.core.segments import split_segments

# Số phiên của ATR dùng cho ngưỡng nhãn (F6.01).
_ATR_SESSIONS = 14


@dataclass(frozen=True)
class ForecastModel:
    """Các phương pháp đang bật, cách tổng hợp và cấu hình của chúng."""

    analyzers: Sequence[Analyzer]
    weights: Mapping[str, float]
    aggregator: Aggregator
    settings: AggregatorConfig
    labels: LabelsConfig
    indicators: IndicatorProvider
    # Trạng thái học đang dùng; trống thì dùng `weights` và không hiệu chỉnh.
    learned: LearnedState | None = None


@dataclass(frozen=True)
class DayResult:
    """Kết quả của một ngày. Có `skip_reasons` thì không có tín hiệu và dự báo.

    `skipped_analyzers` và `analyzer_errors` theo `id` phương pháp.
    """

    as_of: date
    skip_reasons: tuple[str, ...] = ()
    signals: tuple[Signal, ...] = ()
    forecasts: tuple[Forecast, ...] = ()
    skipped_analyzers: dict[str, str] = field(default_factory=dict)
    analyzer_errors: dict[str, str] = field(default_factory=dict)


def forecast_days(
    model: ForecastModel,
    *,
    instrument: Instrument,
    bars: pd.DataFrame,
    actions: Collection[CorporateAction],
    index_bars: pd.DataFrame,
    days: Collection[date],
    min_history_sessions: int,
    history_start: date,
) -> Iterator[DayResult]:
    """Kết quả của từng ngày trong `days`, cũ nhất trước.

    `bars` là giá gốc của mã, `actions` là mọi sự kiện của mã; mỗi ngày chỉ dùng dữ liệu và
    sự kiện đã có tại ngày đó.
    """
    start = pd.Timestamp(history_start)
    history = bars[bars["date"] >= start]
    index_history = index_bars[index_bars["date"] >= start]
    price_dates = set(history["date"].dt.date)

    wanted = sorted(set(days))
    reasons = {
        day: data_skip_reasons(
            instrument,
            price_dates,
            as_of=day,
            min_history_sessions=min_history_sessions,
            history_start=history_start,
        )
        for day in wanted
    }
    segments = split_segments(history, actions, days=[d for d in wanted if not reasons[d]])
    segment = next(segments, None)
    for day in wanted:
        if reasons[day]:
            yield DayResult(as_of=day, skip_reasons=reasons[day])
            continue
        while segment is not None and day > segment.days[-1]:
            segment = next(segments, None)
        assert segment is not None  # ngày không bị bỏ qua luôn thuộc một đoạn
        ctx = AnalysisContext(
            symbol=instrument.symbol,
            as_of=day,
            horizons=tuple(model.labels.horizons),
            bars=segment.bars,
            index_bars=index_history,
            indicators=model.indicators,
        )
        yield _forecast_day(model, ctx)


def _forecast_day(model: ForecastModel, ctx: AnalysisContext) -> DayResult:
    outcome = run_analyzers(model.analyzers, ctx)
    bars, index_bars = ctx.bars, ctx.index_bars
    close = float(bars["close"].iloc[-1])
    data_cutoff = max(table["date"].iloc[-1].date() for table in (bars, index_bars) if len(table))
    atr = float(ctx.indicator("atr", n=_ATR_SESSIONS)["atr"].iloc[-1])

    forecasts = []
    for horizon in ctx.horizons:
        signals = [s for s in outcome.signals if s.horizon == horizon]
        params = None if model.learned is None else model.learned.params.get(horizon)
        weights = model.weights if params is None else params.weights
        forecasts.append(
            build_forecast(
                signals,
                model.aggregator.combine(signals, weights),
                symbol=ctx.symbol,
                as_of=ctx.as_of,
                horizon=horizon,
                weights=weights,
                calibration=None if params is None else params.calibration,
                learned_state_version=(
                    None if params is None or model.learned is None else model.learned.state_id
                ),
                aggregator_id=model.aggregator.id,
                label_rule=_label_rule(model.labels, horizon, atr / close),
                ref_close=close,
                data_cutoff=data_cutoff,
                min_signals=model.settings.min_signals,
                p_min=model.settings.p_min,
                agreement_min=model.settings.agreement_min,
                key_levels=merge_key_levels(
                    signals,
                    price=close,
                    merge_pct=model.settings.key_level_merge_pct,
                    max_levels=model.settings.max_key_levels,
                ),
            )
        )
    return DayResult(
        as_of=ctx.as_of,
        signals=outcome.signals,
        forecasts=tuple(forecasts),
        skipped_analyzers=outcome.skipped,
        analyzer_errors=outcome.errors,
    )


def _label_rule(labels: LabelsConfig, horizon: str, relative_range: float) -> LabelRule:
    """Ngưỡng nhãn tại ngày dự báo; `relative_range` là ATR14 chia giá đóng cửa."""
    sessions = labels.horizons[horizon]
    if labels.method == "fixed":
        threshold = labels.fixed_pct[horizon]
    else:
        threshold = labels.k * relative_range * math.sqrt(sessions)
    return LabelRule(
        method=labels.method,
        horizon_sessions=sessions,
        thr=None if math.isnan(threshold) else threshold,
    )
