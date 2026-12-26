"""Engine backtest walk-forward (F7.01).

Mỗi mã là một đơn vị công việc độc lập: dự báo đi qua đúng `core/forecasting.py` như chạy
hằng ngày, rồi ghép nhãn thực tế và dự báo của từng baseline. Dữ liệu đưa vào đã được cắt tại
ngày cuối của cửa sổ cuối cùng (`backtest/holdout.py`).

Chuỗi giá tính nhãn chỉ điều chỉnh bằng sự kiện đến ngày cắt, không đọc bảng `adjusted_bars`.
"""

import logging
import math
import os
from collections.abc import Callable, Mapping, Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, replace
from datetime import date
from functools import partial
from typing import Any, Literal

import pandas as pd

from stock_analysis.backtest import baselines
from stock_analysis.backtest.holdout import SymbolData
from stock_analysis.backtest.label_series import symbol_label_codes
from stock_analysis.backtest.ml_training import TrainedModels, train_models, training_data
from stock_analysis.backtest.training import (
    CLASSES,
    TrainingSchedule,
    class_counts,
    embargo_sessions,
    last_training_position,
    require_training,
)
from stock_analysis.backtest.windows import EvaluationWindow
from stock_analysis.config.schema import AppConfig
from stock_analysis.core.calendar import TradingCalendar
from stock_analysis.core.errors import StockAnalysisError
from stock_analysis.core.extra_data import ExtraData
from stock_analysis.core.forecasting import ForecastModel, extras_aggregator, forecast_days
from stock_analysis.core.models import Forecast, Signal

logger = logging.getLogger(__name__)

_SHARES = ("up", "side", "down")
# Cột của `forecasts.parquet`, chưa có `run_id`.
COLUMNS = (
    "symbol",
    "horizon",
    "as_of_date",
    "window_id",
    "p_up",
    "p_side",
    "p_down",
    "label",
    "uncertain",
    "confidence",
    "agreement",
    "ref_close",
    "thr",
    "actual",
    "majority",
    "buy_hold",
    "persistence",
    "climatology",
    *(f"climatology_{name}" for name in _SHARES),
    *(f"random_{name}" for name in _SHARES),
)

# Cột của `signals.parquet`: một dòng cho mỗi tín hiệu của một phương pháp tại (mã, ngày, khung).
# `tags` là các mã `metadata["events"]` ngăn bằng dấu phẩy; `fwd_return` chỉ để chấm điểm.
SIGNAL_COLUMNS = (
    "symbol",
    "horizon",
    "as_of_date",
    "analyzer_id",
    "direction",
    "strength",
    "confidence",
    "p_up",
    "p_side",
    "p_down",
    "tags",
    "fwd_return",
)

Row = dict[str, Any]


@dataclass(frozen=True)
class EngineSettings:
    """`windows` là các cửa sổ được chạy; `cutoff` là ngày cuối của cửa sổ muộn nhất."""

    windows: tuple[EvaluationWindow, ...]
    cutoff: date
    history_start: date
    min_history_sessions: int
    anchor: date
    refit_every: int
    min_train_sessions: int
    embargo: int
    random_draws: int
    seed: int
    # Nhịp học lại của mô hình học máy (`learning.refit_every`), khác nhịp của baseline.
    model_refit_every: int
    # Các cửa sổ còn khóa. `None` là nơi gọi chưa cho biết, khi đó không được huấn luyện mô hình.
    locked: tuple[tuple[date, date], ...] | None = None


@dataclass(frozen=True)
class SymbolOutcome:
    """`skip_reason` là lý do đầu tiên khiến một phiên bị bỏ qua, nếu có."""

    symbol: str
    forecasts: int = 0
    skipped_days: int = 0
    skip_reason: str | None = None
    error: str | None = None


@dataclass(frozen=True)
class EngineResult:
    """`forecasts` có các cột `COLUMNS`, xếp theo `(symbol, horizon, as_of_date)`.

    `signals` có các cột `SIGNAL_COLUMNS`, chỉ có khi chạy với `record_signals=True`.
    """

    forecasts: pd.DataFrame
    outcomes: tuple[SymbolOutcome, ...]
    signals: pd.DataFrame | None = None
    # Mô hình của từng mốc học; chỉ có khi một phương pháp đang bật cần mô hình.
    trained: TrainedModels | None = None


@dataclass(frozen=True)
class SignalsResult:
    """Kết quả của `run_signals`: chỉ tín hiệu, không có dự báo, nhãn hay baseline."""

    signals: pd.DataFrame
    outcomes: tuple[SymbolOutcome, ...]


def engine_settings(
    config: AppConfig,
    windows: Sequence[EvaluationWindow],
    *,
    locked: Sequence[tuple[date, date]] | None = None,
) -> EngineSettings:
    """`locked` là ngày đầu và ngày cuối của các cửa sổ còn khóa, bắt buộc khi có học máy."""
    backtest = config.backtest
    return EngineSettings(
        windows=tuple(windows),
        cutoff=max(window.end for window in windows),
        history_start=config.analysis.history_start,
        min_history_sessions=config.quality.min_history_sessions,
        anchor=backtest.test_windows.first,
        refit_every=backtest.refit_every,
        min_train_sessions=backtest.min_train_sessions,
        embargo=embargo_sessions(backtest.embargo, config.labels.horizons),
        random_draws=backtest.random_baseline_draws,
        seed=backtest.seed,
        model_refit_every=config.learning.refit_every,
        locked=None if locked is None else tuple(locked),
    )


def train_schedule(
    model: ForecastModel,
    data: Sequence[SymbolData],
    *,
    index_bars: pd.DataFrame,
    calendar: TradingCalendar,
    settings: EngineSettings,
) -> TrainedModels | None:
    """Huấn luyện mô hình tại mọi mốc của các cửa sổ được chạy; `None` khi không ai cần mô hình.

    Mô hình học chung mọi mã, nên phải gọi với đủ mã và trước khi chia việc theo mã.
    """
    learner = next((item for item in model.analyzers if getattr(item, "needs_model", False)), None)
    if learner is None:
        return None
    if settings.locked is None:
        raise StockAnalysisError(
            "Không huấn luyện được: nơi gọi chưa cho biết các cửa sổ khóa", step="backtest"
        )
    found = training_data(
        data,
        index_bars=index_bars,
        calendar=calendar,
        cutoff=settings.cutoff,
        history_start=settings.history_start,
        labels=model.labels,
        indicators=model.indicators,
    )
    if not found.sessions:
        return TrainedModels({})
    schedule = TrainingSchedule(
        found.sessions, anchor=settings.anchor, refit_every=settings.model_refit_every
    )
    # Thêm mốc của ngày cắt, vì bước tái học cần mốc này dù nó nằm trong cửa sổ khóa.
    days = [found.sessions[-1]] + [
        day
        for day in found.sessions
        if any(window.start <= day <= window.end for window in settings.windows)
    ]
    return train_models(
        found,
        [found.sessions[max(schedule.refit_position(day), 0)] for day in days],
        horizons=model.labels.horizons,
        embargo=settings.embargo,
        locked=settings.locked,
        params=getattr(learner, "params"),  # noqa: B009 - cổng `Analyzer` không khai báo `params`
        seed=settings.seed,
    )


def with_models(
    model_factory: Callable[[], ForecastModel], trained: TrainedModels
) -> Callable[[], ForecastModel]:
    """Hàm dựng mô hình kèm lịch mô hình đã học; vẫn gửi được sang tiến trình khác."""
    return partial(_scheduled, model_factory, trained)


def _scheduled(model_factory: Callable[[], ForecastModel], trained: TrainedModels) -> ForecastModel:
    return replace(model_factory(), schedule=trained.schedule)


def with_extra(
    model_factory: Callable[[], ForecastModel], extra: Mapping[str, ExtraData]
) -> Callable[[], ForecastModel]:
    """Hàm dựng mô hình kèm dữ liệu bổ sung theo mã. Mỗi ngày của backtest chỉ thấy phần đã biết,
    vì ngữ cảnh cắt lại bằng `cut_extra` như lúc chạy hằng ngày."""
    return partial(_supplied, model_factory, extra)


def _supplied(
    model_factory: Callable[[], ForecastModel], extra: Mapping[str, ExtraData]
) -> ForecastModel:
    return replace(model_factory(), extra=extra)


def _before_learning(model_factory: Callable[[], ForecastModel]) -> ForecastModel:
    """Cách tổng hợp cần học chưa có tham số trong engine: tín hiệu được ghi ở đây, phần học tuần tự
    (`walk_forward_learning.py`) mới tổng hợp lại bằng tham số đã học."""
    model = model_factory()
    needy = extras_aggregator(model.aggregator)
    return model if needy is None else replace(model, aggregator=needy.before_learning())


def resolve_workers(setting: int | Literal["auto"], jobs: int) -> int:
    """Số tiến trình chạy thật: không quá số mã."""
    wanted = (os.cpu_count() or 1) if setting == "auto" else setting
    return max(1, min(wanted, jobs))


def _window_of(day: date, windows: Sequence[EvaluationWindow]) -> str:
    return next(w.window_id for w in windows if w.start <= day <= w.end)


def _row(forecast: Forecast, window_id: str) -> Row:
    return {
        "symbol": forecast.symbol,
        "horizon": forecast.horizon,
        "as_of_date": forecast.as_of_date,
        "window_id": window_id,
        "p_up": forecast.p_up,
        "p_side": forecast.p_side,
        "p_down": forecast.p_down,
        "label": forecast.label,
        "uncertain": forecast.uncertain,
        "confidence": forecast.confidence,
        "agreement": forecast.agreement,
        "ref_close": forecast.ref_close,
        "thr": math.nan if forecast.label_rule.thr is None else forecast.label_rule.thr,
    }


def _signal_row(signal: Signal, fwd_return: float) -> Row:
    events = signal.metadata.get("events", ())
    probs = signal.probs
    return {
        "symbol": signal.symbol,
        "horizon": signal.horizon,
        "as_of_date": signal.as_of_date,
        "analyzer_id": signal.analyzer_id,
        "direction": signal.direction,
        "strength": signal.strength,
        "confidence": signal.confidence,
        "p_up": math.nan if probs is None else probs.up,
        "p_side": math.nan if probs is None else probs.side,
        "p_down": math.nan if probs is None else probs.down,
        "tags": ",".join(str(code) for code in events),
        "fwd_return": fwd_return,
    }


@dataclass(frozen=True)
class _Job:
    """Kết quả của một mã: dòng dự báo, dòng tín hiệu và tóm tắt."""

    rows: list[Row]
    signal_rows: list[Row]
    outcome: SymbolOutcome


def _symbol_rows(
    model: ForecastModel,
    data: SymbolData,
    *,
    index_bars: pd.DataFrame,
    calendar: TradingCalendar,
    settings: EngineSettings,
    record_signals: bool = False,
    signals_only: bool = False,
) -> _Job:
    """`signals_only` chỉ ghi tín hiệu: không tính baseline và không đòi đủ nhãn để học."""
    symbol = data.instrument.symbol
    history = data.bars[data.bars["date"] >= pd.Timestamp(settings.history_start)]
    price_days = set(history["date"].dt.date)
    days = [
        day
        for window in settings.windows
        for day in calendar.trading_days(
            window.start, min(window.end, settings.cutoff, calendar.valid_through)
        )
        if day in price_days
    ]
    if not days:
        outcome = SymbolOutcome(symbol, skip_reason="Không có giá trong các cửa sổ kiểm tra")
        return _Job([], [], outcome)

    series = symbol_label_codes(
        history,
        data.actions,
        symbol=symbol,
        cutoff=settings.cutoff,
        history_start=settings.history_start,
        labels=model.labels,
        indicators=model.indicators,
        calendar=calendar,
    )
    sessions, codes = series.sessions, series.codes
    schedule = TrainingSchedule(sessions, anchor=settings.anchor, refit_every=settings.refit_every)

    rows: list[Row] = []
    signal_rows: list[Row] = []
    skipped = 0
    reason: str | None = None
    analyzer_errors: dict[str, tuple[int, str]] = {}
    results = forecast_days(
        model,
        instrument=data.instrument,
        bars=data.bars,
        actions=data.actions,
        index_bars=index_bars,
        days=days,
        min_history_sessions=settings.min_history_sessions,
        history_start=settings.history_start,
    )
    for result in results:
        if result.skip_reasons:
            skipped += 1
            reason = reason or "; ".join(result.skip_reasons)
            continue
        for name, text in result.analyzer_errors.items():
            count, first = analyzer_errors.get(name, (0, f"{result.as_of}: {text}"))
            analyzer_errors[name] = count + 1, first
        position = schedule.position(result.as_of)
        if record_signals or signals_only:
            signal_rows += [
                _signal_row(signal, float(series.returns[signal.horizon][position]))
                for signal in result.signals
            ]
        if signals_only:
            continue
        refit = schedule.refit_position(result.as_of)
        for forecast in result.forecasts:
            horizon = forecast.horizon
            sessions_ahead = model.labels.horizons[horizon]
            counts = class_counts(
                codes[horizon],
                last_training_position(
                    refit, horizon_sessions=sessions_ahead, embargo=settings.embargo
                ),
            )
            require_training(
                counts,
                settings.min_train_sessions,
                symbol=symbol,
                refit_day=sessions[refit],
                horizon=horizon,
            )
            actual = int(codes[horizon][position])
            day = baselines.day_baselines(
                counts,
                codes[horizon],
                position,
                sessions_ahead,
                draws=settings.random_draws,
                seed=settings.seed,
                key=f"{symbol}|{horizon}|{result.as_of}",
            )
            row = _row(forecast, _window_of(result.as_of, settings.windows))
            row |= {
                "actual": CLASSES[actual] if actual >= 0 else None,
                "majority": day.majority,
                "buy_hold": day.buy_hold,
                "persistence": day.persistence,
                "climatology": day.climatology_label,
            }
            for name, values in (("climatology", day.climatology), ("random", day.random)):
                row |= {f"{name}_{part}": values[i] for i, part in enumerate(_SHARES)}
            rows.append(row)

    error = "; ".join(
        f"phương pháp {name} lỗi ở {count} phiên, đầu tiên {first}"
        for name, (count, first) in sorted(analyzer_errors.items())
    )
    outcome = SymbolOutcome(symbol, len(rows), skipped, reason, error or None)
    return _Job(rows, signal_rows, outcome)


def _failed(symbol: str, error: Exception) -> _Job:
    logger.error("không backtest được mã %s: %s", symbol, error, extra={"event": "backtest_failed"})
    text = (
        str(error)
        if isinstance(error, StockAnalysisError)
        else (f"{type(error).__name__}: {error}")
    )
    return _Job([], [], SymbolOutcome(symbol, error=text))


def _run_job(
    model_factory: Callable[[], ForecastModel],
    data: SymbolData,
    index_bars: pd.DataFrame,
    calendar: TradingCalendar,
    settings: EngineSettings,
    record_signals: bool,
    signals_only: bool,
) -> _Job:
    """Công việc của một mã, chạy được trong tiến trình con. Lỗi của mã được trả về."""
    try:
        return _symbol_rows(
            model_factory(),
            data,
            index_bars=index_bars,
            calendar=calendar,
            settings=settings,
            record_signals=record_signals,
            signals_only=signals_only,
        )
    except Exception as error:  # cô lập lỗi theo mã
        return _failed(data.instrument.symbol, error)


def _run_all(
    model_factory: Callable[[], ForecastModel],
    data: Sequence[SymbolData],
    *,
    index_bars: pd.DataFrame,
    calendar: TradingCalendar,
    settings: EngineSettings,
    workers: int,
    record_signals: bool,
    signals_only: bool,
) -> tuple[list[_Job], TrainedModels | None]:
    model, trained = model_factory(), None
    if model.schedule is None:
        trained = train_schedule(
            model, data, index_bars=index_bars, calendar=calendar, settings=settings
        )
    if trained is not None:
        model_factory = with_models(model_factory, trained)
    if extras_aggregator(model.aggregator) is not None:
        model_factory = partial(_before_learning, model_factory)
    jobs = sorted(data, key=lambda item: item.instrument.symbol)
    arguments = [
        (model_factory, job, index_bars, calendar, settings, record_signals, signals_only)
        for job in jobs
    ]
    if workers <= 1 or len(jobs) <= 1:
        return [_run_job(*item) for item in arguments], trained
    done: list[_Job] = []
    with ProcessPoolExecutor(max_workers=min(workers, len(jobs))) as pool:
        futures = [pool.submit(_run_job, *item) for item in arguments]
        for job, future in zip(jobs, futures, strict=True):
            try:
                done.append(future.result())
            except Exception as error:  # tiến trình con chết
                done.append(_failed(job.instrument.symbol, error))
    return done, trained


def _signal_frame(done: Sequence[_Job]) -> pd.DataFrame:
    rows = [row for job in done for row in job.signal_rows]
    frame = pd.DataFrame(rows, columns=list(SIGNAL_COLUMNS))
    frame = frame.sort_values(["symbol", "horizon", "as_of_date", "analyzer_id"], kind="stable")
    return frame.reset_index(drop=True)


def run_engine(
    model_factory: Callable[[], ForecastModel],
    data: Sequence[SymbolData],
    *,
    index_bars: pd.DataFrame,
    calendar: TradingCalendar,
    settings: EngineSettings,
    workers: int = 1,
    record_signals: bool = False,
) -> EngineResult:
    """Chạy mọi mã qua các cửa sổ; kết quả không phụ thuộc số tiến trình và thứ tự chạy.

    `model_factory` phải gửi được sang tiến trình khác khi `workers` lớn hơn 1. Với
    `record_signals=True`, kết quả có thêm bảng tín hiệu; dự báo không đổi. Phương pháp học máy
    được huấn luyện ở tiến trình chính trước khi chia việc.
    """
    done, trained = _run_all(
        model_factory,
        data,
        index_bars=index_bars,
        calendar=calendar,
        settings=settings,
        workers=workers,
        record_signals=record_signals,
        signals_only=False,
    )
    rows = [row for job in done for row in job.rows]
    frame = pd.DataFrame(rows, columns=list(COLUMNS))
    frame = frame.sort_values(["symbol", "horizon", "as_of_date"], kind="stable")
    return EngineResult(
        frame.reset_index(drop=True),
        tuple(job.outcome for job in done),
        _signal_frame(done) if record_signals else None,
        trained,
    )


def run_signals(
    model_factory: Callable[[], ForecastModel],
    data: Sequence[SymbolData],
    *,
    index_bars: pd.DataFrame,
    calendar: TradingCalendar,
    settings: EngineSettings,
    workers: int = 1,
) -> SignalsResult:
    """Chỉ chạy các phương pháp và ghi tín hiệu: không baseline, không đòi đủ nhãn để học."""
    done, _ = _run_all(
        model_factory,
        data,
        index_bars=index_bars,
        calendar=calendar,
        settings=settings,
        workers=workers,
        record_signals=True,
        signals_only=True,
    )
    return SignalsResult(_signal_frame(done), tuple(job.outcome for job in done))
