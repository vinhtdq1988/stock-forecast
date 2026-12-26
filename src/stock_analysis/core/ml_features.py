"""Đặc trưng của mô hình học máy, dùng chung cho lúc học và lúc dự báo (spec 003, FR-005).

Mọi đặc trưng là tỷ lệ tính trên một cửa sổ hữu hạn kết thúc tại chính phiên đó. Nhờ vậy chúng không
đổi khi cả chuỗi giá được nhân một hằng số (điều chỉnh giá), và không nhìn thấy dữ liệu tương lai.

Đây không phải chỉ báo đã đăng ký: đăng ký chỉ báo mới sẽ làm đổi `model_spec_version` của champion.
Đổi cách tính thì tăng `FEATURE_VERSION`; mô hình học bằng bản cũ khi đó bị từ chối.
"""

import numpy as np
import pandas as pd

FEATURE_VERSION = "1"
FEATURES = (
    "return_5",
    "return_20",
    "return_60",
    "gap_mean_20",
    "gap_mean_50",
    "range_position_20",
    "volatility_ratio",
    "volume_ratio",
    "index_return_20",
    "relative_20",
)
# Số phiên ít nhất để một phiên có đủ đặc trưng.
LOOKBACK = 61
# Cộng vào biến động để chuỗi giá đứng yên không gây chia cho 0.
_QUIET = 1e-4
# Làm tròn để sai số dấu phẩy động của phép điều chỉnh giá không đổi mô hình học ra.
_DIGITS = 10


def _windows(values: np.ndarray, size: int) -> np.ndarray:
    """Cửa sổ `size` giá trị cuối của mỗi dòng. Dòng chưa đủ thì toàn `NaN`."""
    padded = np.concatenate([np.full(size - 1, np.nan), values])
    return np.lib.stride_tricks.sliding_window_view(padded, size)


def _log_return(close: np.ndarray, sessions: int) -> np.ndarray:
    found = np.full(len(close), np.nan)
    if len(close) > sessions:
        found[sessions:] = np.log(close[sessions:] / close[:-sessions])
    return found


def _index_return(days: np.ndarray, index_bars: pd.DataFrame, sessions: int) -> np.ndarray:
    """Lợi suất của chỉ số tại phiên cuối cùng của nó không sau từng ngày trong `days`."""
    found = np.full(len(days), np.nan)
    if index_bars.empty:
        return found
    returns = _log_return(index_bars["close"].to_numpy("float64"), sessions)
    rows = np.searchsorted(index_bars["date"].to_numpy(), days, side="right") - 1
    known = rows >= 0
    found[known] = returns[rows[known]]
    return found


def _volume_ratio(volume: np.ndarray) -> np.ndarray:
    """Log của khối lượng trung bình 5 phiên chia 60 phiên; không có giao dịch thì là 0."""
    short, long = _windows(volume, 5).mean(axis=1), _windows(volume, 60).mean(axis=1)
    ratio = np.divide(short, long, out=np.ones(len(volume)), where=long > 0)
    ratio[np.isnan(long)] = np.nan
    return np.log(np.maximum(ratio, 0.01))


def feature_matrix(bars: pd.DataFrame, index_bars: pd.DataFrame) -> np.ndarray:
    """Một dòng đặc trưng cho mỗi phiên của `bars`, theo thứ tự `FEATURES`; thiếu thì là `NaN`.

    `bars` là giá đã điều chỉnh, xếp theo ngày, có cột `date`.
    """
    close = bars["close"].to_numpy("float64")
    daily = _log_return(close, 1)
    low = _windows(bars["low"].to_numpy("float64"), 20).min(axis=1)
    high = _windows(bars["high"].to_numpy("float64"), 20).max(axis=1)
    width = high - low
    position = np.divide(close - low, width, out=np.full(len(close), 0.5), where=width > 0)
    position[np.isnan(width)] = np.nan
    quick, slow = _windows(daily, 20).std(axis=1), _windows(daily, 60).std(axis=1)
    month = _log_return(close, 20)
    market = _index_return(bars["date"].to_numpy(), index_bars, 20)
    columns = [
        _log_return(close, 5),
        month,
        _log_return(close, 60),
        close / _windows(close, 20).mean(axis=1) - 1,
        close / _windows(close, 50).mean(axis=1) - 1,
        position - 0.5,
        np.log((quick + _QUIET) / (slow + _QUIET)),
        _volume_ratio(bars["volume"].to_numpy("float64")),
        market,
        month - market,
    ]
    table: np.ndarray = np.column_stack(columns).round(_DIGITS)
    return table


def latest_features(bars: pd.DataFrame, index_bars: pd.DataFrame) -> tuple[float, ...] | None:
    """Đặc trưng của phiên cuối trong `bars`; `None` khi thiếu lịch sử hoặc thiếu chỉ số."""
    if len(bars) < LOOKBACK:
        return None
    row = feature_matrix(bars.iloc[-LOOKBACK:], index_bars)[-1]
    return tuple(float(value) for value in row) if np.isfinite(row).all() else None
