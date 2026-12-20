"""Engine backtest walk-forward (F7.01).

Mỗi mã là một đơn vị công việc độc lập: dự báo đi qua đúng `core/forecasting.py` như chạy
hằng ngày, rồi ghép nhãn thực tế và dự báo của từng baseline. Dữ liệu đưa vào đã được cắt tại
ngày cuối của cửa sổ cuối cùng (`backtest/holdout.py`).

Chuỗi giá tính nhãn chỉ điều chỉnh bằng sự kiện đến ngày cắt, không đọc bảng `adjusted_bars`.
"""

import logging
import math
import os
from collections.abc import Callable, Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from datetime import date
from typing import Any, Literal

import pandas as pd

from stock_analysis.backtest import baselines
from stock_analysis.backtest.holdout import SymbolData
from stock_analysis.backtest.training import (
    CLASSES,
    TrainingSchedule,
    class_counts,
    embargo_sessions,
    label_codes,
    last_training_position,
    require_training,
)
from stock_analysis.backtest.windows import EvaluationWindow
from stock_analysis.config.schema import AppConfig
from stock_analysis.core.adjustment.series import adjust_series
from stock_analysis.core.calendar import TradingCalendar
from stock_analysis.core.errors import StockAnalysisError
from stock_analysis.core.forecasting import ForecastModel, forecast_days
from stock_analysis.core.labels import make_labels
from stock_analysis.core.models import Forecast

logger = logging.getLogger(__name__)

# Số phiên của ATR dùng cho ngưỡng nhãn (F6.01).
_ATR_SESSIONS = 14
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
    """`forecasts` có các cột `COLUMNS`, xếp theo `(symbol, horizon, as_of_date)`."""

    forecasts: pd.DataFrame
    outcomes: tuple[SymbolOutcome, ...]


def engine_settings(config: AppConfig, windows: Sequence[EvaluationWindow]) -> EngineSettings:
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
    )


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


def _symbol_rows(
    model: ForecastModel,
    data: SymbolData,
    *,
    index_bars: pd.DataFrame,
    calendar: TradingCalendar,
    settings: EngineSettings,
) -> tuple[list[Row], SymbolOutcome]:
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
        return [], SymbolOutcome(symbol, skip_reason="Không có giá trong các cửa sổ kiểm tra")

    adjusted = adjust_series(history, data.actions, as_of=settings.cutoff)
    atr = model.indicators.compute(symbol, "atr", adjusted, n=_ATR_SESSIONS)["atr"]
    sessions = calendar.trading_days(
        max(settings.history_start, calendar.valid_from),
        min(settings.cutoff, calendar.valid_through),
    )
    adjusted_days = list(adjusted["date"].dt.date)
    codes = {
        horizon: label_codes(
            make_labels(adjusted, horizon, labels=model.labels, calendar=calendar, atr14=atr),
            adjusted_days,
            sessions,
        )
        for horizon in model.labels.horizons
    }
    schedule = TrainingSchedule(sessions, anchor=settings.anchor, refit_every=settings.refit_every)

    rows: list[Row] = []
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
            climatology = baselines.climatology(counts)
            random = baselines.random_shares(
                counts,
                draws=settings.random_draws,
                seed=settings.seed,
                key=f"{symbol}|{horizon}|{result.as_of}",
            )
            usual = CLASSES[baselines.majority(counts)]
            row = _row(forecast, _window_of(result.as_of, settings.windows))
            row |= {
                "actual": CLASSES[actual] if actual >= 0 else None,
                "majority": usual,
                "buy_hold": CLASSES[baselines.buy_hold()],
                "persistence": CLASSES[
                    baselines.persistence(codes[horizon], position, sessions_ahead)
                ],
                "climatology": usual,
            }
            for name, values in (("climatology", climatology), ("random", random)):
                row |= {f"{name}_{part}": float(values[i]) for i, part in enumerate(_SHARES)}
            rows.append(row)

    error = "; ".join(
        f"phương pháp {name} lỗi ở {count} phiên, đầu tiên {first}"
        for name, (count, first) in sorted(analyzer_errors.items())
    )
    return rows, SymbolOutcome(symbol, len(rows), skipped, reason, error or None)


def _failed(symbol: str, error: Exception) -> tuple[list[Row], SymbolOutcome]:
    logger.error("không backtest được mã %s: %s", symbol, error, extra={"event": "backtest_failed"})
    text = (
        str(error)
        if isinstance(error, StockAnalysisError)
        else (f"{type(error).__name__}: {error}")
    )
    return [], SymbolOutcome(symbol, error=text)


def _run_job(
    model_factory: Callable[[], ForecastModel],
    data: SymbolData,
    index_bars: pd.DataFrame,
    calendar: TradingCalendar,
    settings: EngineSettings,
) -> tuple[list[Row], SymbolOutcome]:
    """Công việc của một mã, chạy được trong tiến trình con. Lỗi của mã được trả về."""
    try:
        return _symbol_rows(
            model_factory(), data, index_bars=index_bars, calendar=calendar, settings=settings
        )
    except Exception as error:  # cô lập lỗi theo mã
        return _failed(data.instrument.symbol, error)


def run_engine(
    model_factory: Callable[[], ForecastModel],
    data: Sequence[SymbolData],
    *,
    index_bars: pd.DataFrame,
    calendar: TradingCalendar,
    settings: EngineSettings,
    workers: int = 1,
) -> EngineResult:
    """Chạy mọi mã qua các cửa sổ; kết quả không phụ thuộc số tiến trình và thứ tự chạy.

    `model_factory` phải gửi được sang tiến trình khác khi `workers` lớn hơn 1.
    """
    jobs = sorted(data, key=lambda item: item.instrument.symbol)
    arguments = [(model_factory, job, index_bars, calendar, settings) for job in jobs]
    if workers <= 1 or len(jobs) <= 1:
        done = [_run_job(*item) for item in arguments]
    else:
        with ProcessPoolExecutor(max_workers=min(workers, len(jobs))) as pool:
            futures = [pool.submit(_run_job, *item) for item in arguments]
            done = []
            for job, future in zip(jobs, futures, strict=True):
                try:
                    done.append(future.result())
                except Exception as error:  # tiến trình con chết
                    done.append(_failed(job.instrument.symbol, error))

    rows = [row for found, _ in done for row in found]
    frame = pd.DataFrame(rows, columns=list(COLUMNS))
    frame = frame.sort_values(["symbol", "horizon", "as_of_date"], kind="stable")
    return EngineResult(frame.reset_index(drop=True), tuple(outcome for _, outcome in done))
