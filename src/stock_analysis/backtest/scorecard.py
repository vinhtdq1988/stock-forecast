"""Scorecard của dự báo thật (FR-019, F11.01): hàm thuần, không đọc cơ sở dữ liệu.

Dùng lại đúng các phần của `evaluate()` (`ScoredFrame`, `DayResampler`, các chỉ số và khoảng tin
cậy bootstrap theo ngày), nên số của dự báo thật và số của backtest cùng một công thức. Mỗi ô là
một khung dự báo cộng một cửa sổ; cửa sổ là số **phiên có kết quả** gần nhất, hoặc `all` (lũy kế).

Dải kỳ vọng lấy từ backtest cùng `model_spec_version`: rút nhiều cửa sổ cùng độ dài từ các dự
báo của backtest, tính chỉ số của từng cửa sổ, lấy hai phân vị của `band`.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Literal

import numpy as np
import pandas as pd

from stock_analysis.backtest.baselines import BASELINES
from stock_analysis.backtest.bootstrap import effective_sample_size, window_weights
from stock_analysis.backtest.engine import COLUMNS
from stock_analysis.backtest.evaluate import DayResampler, ScoredFrame
from stock_analysis.backtest.metrics_classification import accuracy, balanced_accuracy, number
from stock_analysis.backtest.metrics_directional import directional, directional_arrays
from stock_analysis.backtest.metrics_probability import brier_rows
from stock_analysis.config.schema import BootstrapConfig
from stock_analysis.core.models import ScoredForecast

Position = Literal["within", "below", "above", "none"]
Quality = Literal["good", "bad", "neutral", "none"]

WINDOW_ALL = "all"
METRICS = ("balanced_accuracy", "brier", "directional_diff")
# Chiều tốt của từng chỉ số: +1 là càng cao càng tốt, −1 là càng thấp càng tốt (Brier).
POLARITY: Mapping[str, int] = {"balanced_accuracy": 1, "brier": -1, "directional_diff": 1}

_LABEL_BASELINES = ("majority", "buy_hold", "persistence", "climatology")
_HIT = "hit::"
_BRIER = "brier::"


@dataclass(frozen=True)
class ScorecardSettings:
    """`horizons` là số phiên của từng khung (để chọn độ dài khối bootstrap); `windows` là số phiên
    có kết quả của từng cửa sổ; `band` là hai phân vị của dải kỳ vọng."""

    horizons: Mapping[str, int]
    windows: tuple[int, ...]
    band: tuple[float, float]
    min_effective_samples: int
    bootstrap: BootstrapConfig
    seed: int


def position_of(value: float | None, band: Sequence[float] | None) -> Position:
    """Vị trí của `value` so với `band`; thiếu một trong hai thì `none`."""
    if value is None or band is None:
        return "none"
    if value < band[0]:
        return "below"
    if value > band[1]:
        return "above"
    return "within"


def quality_of(metric: str, position: Position) -> Quality:
    """“Tốt” hay “xấu” của một vị trí, theo chiều của chỉ số. Trong dải thì trung tính."""
    if position == "none":
        return "none"
    if position == "within":
        return "neutral"
    better = (position == "above") == (POLARITY[metric] > 0)
    return "good" if better else "bad"


def _baseline_row(row: ScoredForecast, name: str) -> Any:
    return next((item for item in row.baselines if item.baseline == name), None)


def _frame_row(row: ScoredForecast) -> dict[str, Any] | None:
    """Một dòng của bảng; `None` khi chưa có nhãn thực hoặc thiếu một baseline."""
    forecast, outcome = row.forecast, row.outcome
    found = {name: _baseline_row(row, name) for name in BASELINES}
    if outcome.actual is None or any(item is None for item in found.values()):
        return None
    if any(found[name].predicted_label is None for name in _LABEL_BASELINES):
        return None
    climatology, random = found["climatology"], found["random"]
    values: dict[str, Any] = {
        "symbol": forecast.symbol,
        "horizon": forecast.horizon,
        "as_of_date": forecast.as_of_date,
        "window_id": "live",
        "p_up": forecast.p_up,
        "p_side": forecast.p_side,
        "p_down": forecast.p_down,
        "label": forecast.label,
        "uncertain": forecast.uncertain,
        "confidence": forecast.confidence,
        "agreement": forecast.agreement,
        "ref_close": forecast.ref_close,
        "thr": outcome.thr,
        "actual": outcome.actual,
        **{name: found[name].predicted_label for name in _LABEL_BASELINES},
        "climatology_up": climatology.p_up,
        "climatology_side": climatology.p_side,
        "climatology_down": climatology.p_down,
        "random_up": random.p_up,
        "random_side": random.p_side,
        "random_down": random.p_down,
    }
    for signal in row.signals:
        informative = signal.informative
        hit = signal.directional_hit
        values[_HIT + signal.analyzer_id] = float(hit) if informative and hit is not None else None
        brier = signal.brier
        values[_BRIER + signal.analyzer_id] = brier if informative else None
    return values


def live_frame(rows: Sequence[ScoredForecast]) -> pd.DataFrame:
    """Bảng dự báo thật có các cột của `engine.COLUMNS` (như đầu vào của `evaluate()`), cộng
    các cột `hit::<phương pháp>` và `brier::<phương pháp>`. Dòng thiếu nhãn thực hoặc baseline
    bị bỏ."""
    found = [values for row in rows if (values := _frame_row(row)) is not None]
    frame = pd.DataFrame(found, columns=[*COLUMNS]) if not found else pd.DataFrame(found)
    extra = [name for name in frame.columns if name not in COLUMNS]
    frame = frame[[*COLUMNS, *sorted(extra)]]
    for name in extra:
        frame[name] = pd.to_numeric(frame[name], errors="coerce")
    return frame


def _json_float(value: Any) -> float | None:
    return None if value is None else number(value)


def _band_of(samples: np.ndarray, band: tuple[float, float]) -> list[float] | None:
    known = samples[~np.isnan(samples)]
    if not len(known):
        return None
    low, high = np.quantile(known, list(band))
    return [float(low), float(high)]


def _model_samples(
    resampler: DayResampler, scored: ScoredFrame, chosen: np.ndarray
) -> dict[str, Any]:
    """Mẫu bootstrap của ba chỉ số chính của mô hình."""
    confusion = resampler.confusion("model", chosen)
    _, hit, base = directional_arrays(confusion)
    return {
        "balanced_accuracy": balanced_accuracy(confusion),
        "brier": resampler.mean(scored.brier, chosen),
        "directional_diff": hit - base,
        "accuracy": accuracy(confusion),
    }


def _model_values(scored: ScoredFrame, chosen: np.ndarray) -> dict[str, float | None]:
    confusion = scored.confusion("model", chosen)
    return {
        "balanced_accuracy": number(balanced_accuracy(confusion)),
        "brier": float(scored.brier[chosen].mean()),
        "directional_diff": directional(confusion)["diff"],
    }


def _baseline_diffs(
    resampler: DayResampler,
    scored: ScoredFrame,
    chosen: np.ndarray,
    values: Mapping[str, float | None],
    samples: Mapping[str, Any],
) -> dict[str, dict[str, Any]]:
    """Với từng chỉ số: chênh lệch (mô hình − baseline) và khoảng tin cậy, theo năm baseline."""
    found: dict[str, dict[str, Any]] = {metric: {} for metric in METRICS}
    for name in BASELINES:
        confusion = scored.confusion(name, chosen)
        samples_confusion = resampler.confusion(name, chosen)
        _, hit, base = directional_arrays(samples_confusion)
        brier = brier_rows(scored.truth, scored.shares[name])
        baseline_values = {
            "balanced_accuracy": number(balanced_accuracy(confusion)),
            "brier": float(brier[chosen].mean()),
            "directional_diff": directional(confusion)["diff"],
        }
        baseline_samples = {
            "balanced_accuracy": balanced_accuracy(samples_confusion),
            "brier": resampler.mean(brier, chosen),
            "directional_diff": hit - base,
        }
        for metric in METRICS:
            mine, theirs = values[metric], baseline_values[metric]
            found[metric][name] = {
                "diff": None if mine is None or theirs is None else mine - theirs,
                "ci": resampler.interval(samples[metric] - baseline_samples[metric]),
            }
    return found


def _expected_band(
    backtest: ScoredFrame, window: int, *, sessions_ahead: int, settings: ScorecardSettings
) -> dict[str, list[float] | None]:
    """Dải kỳ vọng của ba chỉ số cho cửa sổ `window` phiên, rút từ các dự báo của backtest."""
    block = settings.bootstrap.block_multiple * sessions_ahead
    resampler = DayResampler(backtest, block=block, settings=settings.bootstrap, seed=settings.seed)
    resampler.weights = window_weights(
        resampler.days, window, block, settings.bootstrap.samples, settings.seed
    )
    chosen = np.ones(len(backtest.frame), dtype=bool)
    samples = _model_samples(resampler, backtest, chosen)
    return {metric: _band_of(samples[metric], settings.band) for metric in METRICS}


@dataclass
class _Source:
    """Dự báo của backtest cho một khung, đã đổi thành mảng, kèm bộ nhớ đệm dải theo độ dài."""

    scored: ScoredFrame | None
    days: int
    bands: dict[int, dict[str, list[float] | None]]


def _backtest_source(backtest: pd.DataFrame | None, horizon: str) -> _Source:
    if backtest is None:
        return _Source(None, 0, {})
    part = backtest[(backtest["horizon"] == horizon) & backtest["actual"].notna()]
    if part.empty:
        return _Source(None, 0, {})
    scored = ScoredFrame(part.reset_index(drop=True))
    return _Source(scored, int(scored.frame["as_of_date"].nunique()), {})


def _cell(
    kind: str, scope: str, horizon: str, window: str, frame: pd.DataFrame, **extra: Any
) -> dict[str, Any]:
    return {
        "kind": kind,
        "scope": scope,
        "horizon": horizon,
        "window": window,
        "n": len(frame),
        "n_effective": None,
        "sessions": int(frame["as_of_date"].nunique()),
        "status": "insufficient",
        "reason": None,
        "band_reason": None,
        "metrics": None,
        **extra,
    }


def _headline(
    header: dict[str, Any],
    scored: ScoredFrame,
    resampler: DayResampler,
    source: _Source,
    *,
    window: int | None,
    sessions_ahead: int,
    settings: ScorecardSettings,
) -> None:
    """Điền số liệu, trạng thái và dải vào ô chính (toàn bộ mã) của một cửa sổ."""
    everything = np.ones(len(scored.frame), dtype=bool)
    samples = _model_samples(resampler, scored, everything)
    values = _model_values(scored, everything)
    model_accuracy = accuracy(scored.confusion("model", everything))
    effective = effective_sample_size(float(model_accuracy), samples["accuracy"])
    header["n_effective"] = None if effective is None else round(effective)
    if effective is None or round(effective) < settings.min_effective_samples:
        header["reason"] = "low_effective_samples"
    else:
        header["status"], header["reason"] = "ok", None

    bands: dict[str, list[float] | None] = dict.fromkeys(METRICS)
    length = resampler.days if window is None else window
    if source.scored is None:
        header["band_reason"] = "no_backtest"
    elif source.days < length:
        header["band_reason"] = "backtest_too_short"
    else:
        if length not in source.bands:
            source.bands[length] = _expected_band(
                source.scored, length, sessions_ahead=sessions_ahead, settings=settings
            )
        bands = source.bands[length]
    differences = _baseline_diffs(resampler, scored, everything, values, samples)
    metrics = {}
    for metric in METRICS:
        position = position_of(values[metric], bands[metric])
        graded = quality_of(metric, position) if header["status"] == "ok" else "none"
        metrics[metric] = {
            "value": _json_float(values[metric]),
            "ci": resampler.interval(samples[metric]),
            "baseline_diff": differences[metric],
            "band": bands[metric],
            "position": position,
            "quality": graded,
        }
    header["metrics"] = metrics


def _symbol_cells(
    base: dict[str, Any], scored: ScoredFrame, resampler: DayResampler
) -> list[dict[str, Any]]:
    cells = []
    frame = scored.frame
    for symbol in sorted(set(frame["symbol"])):
        chosen = (frame["symbol"] == symbol).to_numpy()
        part = frame[chosen]
        samples = _model_samples(resampler, scored, chosen)
        values = _model_values(scored, chosen)
        cell = _cell("symbol", str(symbol), base["horizon"], base["window"], part)
        cell["status"], cell["reason"] = base["status"], base["reason"]
        cell["metrics"] = {
            metric: {
                "value": _json_float(values[metric]),
                "ci": resampler.interval(samples[metric]),
            }
            for metric in METRICS
        }
        cells.append(cell)
    return cells


def _analyzer_cells(
    base: dict[str, Any], scored: ScoredFrame, resampler: DayResampler
) -> list[dict[str, Any]]:
    frame = scored.frame
    names = sorted(name[len(_HIT) :] for name in frame.columns if name.startswith(_HIT))
    cells = []
    for name in names:
        informative = frame[_BRIER + name].notna().to_numpy()
        metrics: dict[str, dict[str, Any]] = {}
        for metric, column in (("directional_hit_rate", _HIT + name), ("brier", _BRIER + name)):
            values = frame[column].to_numpy(dtype=float)
            chosen = ~np.isnan(values)
            if not chosen.any():
                metrics[metric] = {"value": None, "ci": None}
                continue
            metrics[metric] = {
                "value": float(values[chosen].mean()),
                "ci": resampler.interval(resampler.mean(np.nan_to_num(values), chosen)),
            }
        cell = _cell("analyzer", name, base["horizon"], base["window"], frame[informative])
        cell["status"], cell["reason"] = base["status"], base["reason"]
        cell["metrics"] = metrics
        cells.append(cell)
    return cells


def _horizon_cells(
    horizon: str,
    sessions_ahead: int,
    frame: pd.DataFrame,
    source: _Source,
    settings: ScorecardSettings,
) -> list[dict[str, Any]]:
    days = sorted(set(frame["as_of_date"]))
    cells: list[dict[str, Any]] = []
    for window in (*settings.windows, None):
        label = WINDOW_ALL if window is None else str(window)
        if window is not None and len(days) < window:
            header = _cell("all", "all", horizon, label, frame)
            header["reason"] = "window_not_full"
            cells.append(header)
            continue
        chosen = frame if window is None else frame[frame["as_of_date"].isin(days[-window:])]
        chosen = chosen.reset_index(drop=True)
        header = _cell("all", "all", horizon, label, chosen)
        cells.append(header)
        if chosen.empty:
            header["reason"] = "low_effective_samples"
            continue
        scored = ScoredFrame(chosen)
        resampler = DayResampler(
            scored,
            block=settings.bootstrap.block_multiple * sessions_ahead,
            settings=settings.bootstrap,
            seed=settings.seed,
        )
        _headline(
            header,
            scored,
            resampler,
            source,
            window=window,
            sessions_ahead=sessions_ahead,
            settings=settings,
        )
        cells.extend(_symbol_cells(header, scored, resampler))
        cells.extend(_analyzer_cells(header, scored, resampler))
    return cells


def build_scorecard(
    rows: Sequence[ScoredForecast],
    *,
    backtest: pd.DataFrame | None,
    settings: ScorecardSettings,
) -> dict[str, Any]:
    """Khung `payload` của snapshot: `{"cells": [...], "band_reason": ...}`.

    `rows` là dự báo thật đã chấm (chỉ kết quả `ok` hiện hành). `backtest` là bảng dự báo của
    lần backtest cùng model spec (cột của `engine.COLUMNS`), hoặc `None` khi chưa có: khi đó
    mọi ô không có dải (`band_reason` là `no_backtest`).
    """
    frame = live_frame(rows)
    cells: list[dict[str, Any]] = []
    for horizon, sessions_ahead in settings.horizons.items():
        part = frame[frame["horizon"] == horizon]
        source = _backtest_source(backtest, horizon)
        cells.extend(_horizon_cells(horizon, sessions_ahead, part, source, settings))
    return {"cells": cells, "band_reason": "no_backtest" if backtest is None else None}
