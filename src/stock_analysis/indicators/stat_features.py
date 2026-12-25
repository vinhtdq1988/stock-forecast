"""Đặc trưng thống kê của một chuỗi giá (F4.06). Định nghĩa ở `contracts/analysis-methods.md`.

Mọi chỉ báo tính cuốn: giá trị tại một dòng chỉ phụ thuộc cửa sổ kết thúc ở dòng đó.
"""

import numpy as np
import pandas as pd
from numpy.lib.stride_tricks import sliding_window_view

from stock_analysis.indicators.smoothing import column, frame, safe_divide, shift
from stock_analysis.registry import register_indicator

_HURST_CHUNKS = (8, 16, 32, 64)


def _log_returns(close: np.ndarray) -> np.ndarray:
    found: np.ndarray = np.log(close / shift(close))
    return found


def _windows(values: np.ndarray, n: int) -> np.ndarray:
    """Cửa sổ `n` dòng; dòng `i` của kết quả kết thúc ở dòng `i + n − 1`."""
    if len(values) < n:
        return np.empty((0, n))
    return sliding_window_view(values, n)


def _placed(length: int, n: int, found: np.ndarray) -> np.ndarray:
    result = np.full(length, np.nan)
    if length >= n:
        result[n - 1 :] = found
    return result


@register_indicator(
    id="log_return",
    version="1",
    inputs=("close",),
    outputs=("log_return",),
    min_lookback=lambda p: 2,
)
def log_return(bars: pd.DataFrame) -> pd.DataFrame:
    return frame(bars, 2, log_return=_log_returns(column(bars, "close")))


@register_indicator(
    id="moments",
    version="1",
    inputs=("close",),
    outputs=("skew", "kurtosis"),
    defaults={"window": 60},
    min_lookback=lambda p: p["window"] + 1,
)
def moments(bars: pd.DataFrame, window: int) -> pd.DataFrame:
    """Độ lệch và độ nhọn dư của lợi suất log trong cửa sổ (mô-men theo tổng thể)."""
    returns = _log_returns(column(bars, "close"))
    parts = _windows(returns, window)
    centred = parts - parts.mean(axis=1, keepdims=True)
    variance = (centred**2).mean(axis=1)
    skew = safe_divide((centred**3).mean(axis=1), variance**1.5, np.nan)
    kurtosis = safe_divide((centred**4).mean(axis=1), variance**2, np.nan) - 3
    length = len(returns)
    return frame(
        bars,
        window + 1,
        skew=_placed(length, window, skew),
        kurtosis=_placed(length, window, kurtosis),
    )


@register_indicator(
    id="acf",
    version="1",
    inputs=("close",),
    outputs=("acf",),
    defaults={"window": 60, "lag": 1},
    min_lookback=lambda p: p["window"] + 1,
)
def acf(bars: pd.DataFrame, window: int, lag: int) -> pd.DataFrame:
    """Tự tương quan mẫu của lợi suất log ở độ trễ `lag`."""
    returns = _log_returns(column(bars, "close"))
    parts = _windows(returns, window)
    centred = parts - parts.mean(axis=1, keepdims=True)
    top = (centred[:, lag:] * centred[:, : window - lag]).sum(axis=1)
    found = safe_divide(top, (centred**2).sum(axis=1), np.nan)
    return frame(bars, window + 1, acf=_placed(len(returns), window, found))


@register_indicator(
    id="zscore",
    version="1",
    inputs=("close",),
    outputs=("zscore",),
    defaults={"window": 20},
    min_lookback=lambda p: p["window"],
)
def zscore(bars: pd.DataFrame, window: int) -> pd.DataFrame:
    close = column(bars, "close")
    parts = _windows(close, window)
    spread = parts.std(axis=1, ddof=1)
    found = safe_divide(parts[:, -1] - parts.mean(axis=1), spread, np.nan)
    return frame(bars, window, zscore=_placed(len(close), window, found))


@register_indicator(
    id="linreg",
    version="1",
    inputs=("close",),
    outputs=("slope", "r2", "t"),
    defaults={"window": 60},
    min_lookback=lambda p: p["window"],
)
def linreg(bars: pd.DataFrame, window: int) -> pd.DataFrame:
    """Hồi quy OLS giá đóng cửa theo chỉ số phiên: độ dốc, R² và t của độ dốc."""
    close = column(bars, "close")
    parts = _windows(close, window)
    x = np.arange(window, dtype=float) - (window - 1) / 2
    sxx = float((x**2).sum())
    centred = parts - parts.mean(axis=1, keepdims=True)
    # Không dùng phép nhân ma trận: BLAS có thể đổi bit cuối theo độ dài chuỗi.
    slope = (centred * x).sum(axis=1) / sxx
    total = (centred**2).sum(axis=1)
    residual = np.clip(total - slope**2 * sxx, 0.0, None)
    r2 = 1 - safe_divide(residual, total, 1.0)
    error = np.sqrt(residual / (window - 2) / sxx)
    t = safe_divide(slope, error, np.nan)
    length = len(close)
    return frame(
        bars,
        window,
        slope=_placed(length, window, slope),
        r2=_placed(length, window, r2),
        t=_placed(length, window, t),
    )


def rescaled_range_exponent(returns: np.ndarray) -> float:
    """Hurst theo R/S: hệ số góc của log(R/S trung bình) theo log(cỡ đoạn). `NaN` nếu thiếu."""
    sizes: list[int] = []
    values: list[float] = []
    for size in _HURST_CHUNKS:
        count = len(returns) // size
        if count < 1:
            continue
        chunks = returns[len(returns) - count * size :].reshape(count, size)
        walk = np.cumsum(chunks - chunks.mean(axis=1, keepdims=True), axis=1)
        spread = chunks.std(axis=1)
        usable = spread > 0
        if not usable.any():
            continue
        ratio = (walk.max(axis=1) - walk.min(axis=1))[usable] / spread[usable]
        sizes.append(size)
        values.append(float(ratio.mean()))
    if len(sizes) < 2:
        return float("nan")
    return float(np.polyfit(np.log(sizes), np.log(values), 1)[0])


@register_indicator(
    id="hurst",
    version="1",
    inputs=("close",),
    outputs=("hurst",),
    defaults={"window": 120},
    min_lookback=lambda p: p["window"] + 1,
)
def hurst(bars: pd.DataFrame, window: int) -> pd.DataFrame:
    returns = _log_returns(column(bars, "close"))
    result = np.full(len(returns), np.nan)
    for end in range(window, len(returns)):
        result[end] = rescaled_range_exponent(returns[end - window + 1 : end + 1])
    return frame(bars, window + 1, hurst=result)


@register_indicator(
    id="ewma_vol",
    version="1",
    inputs=("close",),
    outputs=("ewma_vol",),
    defaults={"halflife": 20},
    min_lookback=lambda p: 2,
)
def ewma_vol(bars: pd.DataFrame, halflife: int) -> pd.DataFrame:
    """Căn của EWMA bình phương lợi suất log; khởi động bằng bình phương lợi suất đầu."""
    returns = _log_returns(column(bars, "close"))
    alpha = 1 - 0.5 ** (1 / halflife)
    result = np.full(len(returns), np.nan)
    variance = float("nan")
    for position in range(1, len(returns)):
        square = float(returns[position]) ** 2
        variance = square if np.isnan(variance) else variance + alpha * (square - variance)
        result[position] = np.sqrt(variance)
    return frame(bars, 2, ewma_vol=result)
