"""Đường tính toán chung từ giá gốc đến dự báo, cho một ngày hoặc nhiều ngày của một mã.

Chạy hằng ngày và backtest đều đi qua đây, nên một ngày cho cùng kết quả dù tính riêng hay
tính cả khoảng. File này không đọc kho dữ liệu và không kiểm tra dữ liệu đã qua `quality`,
`adjust` hay chưa; việc đó thuộc nơi gọi.
"""

import math
from collections.abc import Collection, Iterator, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import date
from typing import cast

import pandas as pd

from stock_analysis.aggregators.frame import build_forecast
from stock_analysis.aggregators.key_levels import merge_key_levels
from stock_analysis.config.schema import AggregatorConfig, LabelsConfig
from stock_analysis.core.analyzer import run_analyzers
from stock_analysis.core.context import AnalysisContext, IndicatorProvider
from stock_analysis.core.extra_data import ExtraData
from stock_analysis.core.learned import LearnedState
from stock_analysis.core.linear_model import LinearModel, ModelSchedule
from stock_analysis.core.models import (
    Combination,
    CorporateAction,
    Forecast,
    Instrument,
    LabelRule,
    Signal,
)
from stock_analysis.core.ports import Aggregator, AggregatorExtras, Analyzer, ExtrasAggregator
from stock_analysis.core.quality.eligibility import data_skip_reasons
from stock_analysis.core.regime import RegimeHistory, detect_regime, regime_history
from stock_analysis.core.segments import split_segments

# Số phiên của ATR dùng cho ngưỡng nhãn (F6.01).
_ATR_SESSIONS = 14


def extras_aggregator(aggregator: Aggregator) -> ExtrasAggregator | None:
    """Chính `aggregator` khi nó khai báo `needs_extras = True`; plugin cũ thì `None`."""
    if getattr(aggregator, "needs_extras", False) is not True:
        return None
    return cast(ExtrasAggregator, aggregator)


def combine_signals(
    aggregator: Aggregator,
    signals: Sequence[Signal],
    weights: Mapping[str, float],
    extras: AggregatorExtras,
) -> Combination:
    """Tổng hợp trong backtest và lúc học. Chưa học được gì thì dùng `before_learning`.

    Vận hành không đi qua hàm này: thiếu mô hình được duyệt thì không có dự báo, trừ safe mode
    (`usable_without_learning`).
    """
    needy = extras_aggregator(aggregator)
    if needy is None:
        return aggregator.combine(signals, weights)
    if needy.missing(extras) is not None:
        return needy.before_learning().combine(signals, weights)
    return needy.combine(signals, weights, extras)


def aggregator_regimes(
    aggregator: Aggregator, index_bars: pd.DataFrame, history_start: date
) -> RegimeHistory | None:
    """Chế độ của mọi phiên, tính như lúc vận hành; `None` khi cách tổng hợp không dùng chế độ."""
    needy = extras_aggregator(aggregator)
    if needy is None:
        return None
    known = index_bars[index_bars["date"] >= pd.Timestamp(history_start)]
    return regime_history(known, needy.regime_params)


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
    # Mô hình học máy theo từng mốc học, chỉ có trong backtest. Trống thì dùng mô hình đã duyệt
    # trong `learned`.
    schedule: ModelSchedule | None = None
    # Dữ liệu bổ sung theo mã, chỉ có khi một phương pháp đang bật cần tới.
    extra: Mapping[str, ExtraData] = field(default_factory=dict)

    @property
    def needs_extra_data(self) -> bool:
        """Có phương pháp nào khai báo `needs_extra_data = True` không."""
        return any(getattr(item, "needs_extra_data", False) is True for item in self.analyzers)

    def models_at(self, day: date) -> dict[str, LinearModel]:
        """Mô hình học máy của từng khung dùng cho ngày `day`."""
        if self.schedule is not None:
            return self.schedule.at(day)
        params = {} if self.learned is None else self.learned.params
        return {name: item.ml_trend for name, item in params.items() if item.ml_trend is not None}


def usable_without_learning(model: ForecastModel) -> ForecastModel:
    """Mô hình dùng trong safe mode khi không có bản dự phòng.

    Cách tổng hợp không chạy được khi chưa học thì thay bằng bỏ phiếu với trọng số khởi tạo.
    """
    needy = extras_aggregator(model.aggregator)
    if needy is None or needy.missing(AggregatorExtras()) is None:
        return model
    return replace(model, aggregator=needy.before_learning())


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
            models=model.models_at(day),
            extra=model.extra.get(instrument.symbol),
        )
        yield _forecast_day(model, ctx)


def _forecast_day(model: ForecastModel, ctx: AnalysisContext) -> DayResult:
    outcome = run_analyzers(model.analyzers, ctx)
    bars, index_bars = ctx.bars, ctx.index_bars
    close = float(bars["close"].iloc[-1])
    data_cutoff = max(table["date"].iloc[-1].date() for table in (bars, index_bars) if len(table))
    atr = float(ctx.indicator("atr", n=_ATR_SESSIONS)["atr"].iloc[-1])

    needy = extras_aggregator(model.aggregator)
    regime = None if needy is None else detect_regime(index_bars, ctx.as_of, needy.regime_params)
    forecasts = []
    for horizon in ctx.horizons:
        signals = [s for s in outcome.signals if s.horizon == horizon]
        params = None if model.learned is None else model.learned.params.get(horizon)
        weights = model.weights if params is None else params.weights
        if needy is None:
            combination = model.aggregator.combine(signals, weights)
        else:
            extras = AggregatorExtras(regime, params)
            if (reason := needy.missing(extras)) is not None:
                return DayResult(as_of=ctx.as_of, skip_reasons=(reason,))
            combination = needy.combine(signals, weights, extras)
            weights = needy.weights_for(weights, extras)
        forecasts.append(
            build_forecast(
                signals,
                combination,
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
            ).model_copy(update={"regime": regime})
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
