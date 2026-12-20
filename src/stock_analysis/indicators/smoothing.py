"""Phép làm mượt và phép tính trên cửa sổ dùng chung cho các chỉ báo.

Mọi hàm chỉ dùng dữ liệu đến dòng hiện tại. Dòng chưa đủ dữ liệu là `NaN`. Cách khởi động
của EMA và Wilder giống TA-Lib: giá trị đầu là trung bình cộng của `n` giá trị đầu tiên.
"""

from collections.abc import Callable

import numpy as np
import pandas as pd
from numpy.lib.stride_tricks import sliding_window_view

Array = np.ndarray


def column(bars: pd.DataFrame, name: str) -> Array:
    """Một cột của bảng giá dưới dạng số thực."""
    values: Array = bars[name].to_numpy(dtype="float64")
    return values


def frame(bars: pd.DataFrame, min_lookback: int, **values: Array) -> pd.DataFrame:
    """Ghép các cột kết quả theo chỉ mục của `bars`; dòng trước `min_lookback` là `NaN`."""
    result = pd.DataFrame(values, index=bars.index, dtype="float64")
    result.iloc[: min_lookback - 1] = np.nan
    return result


def _seeded(values: Array, n: int, step: Callable[[float, float], float]) -> Array:
    """Lấy trung bình `n` giá trị đầu làm mốc, rồi cập nhật từng dòng bằng `step`."""
    result = np.full(len(values), np.nan)
    known = np.flatnonzero(~np.isnan(values))
    if not len(known) or len(values) - known[0] < n:
        return result
    first = int(known[0]) + n - 1
    current = float(values[known[0] : first + 1].mean())
    result[first] = current
    for position in range(first + 1, len(values)):
        current = step(current, float(values[position]))
        result[position] = current
    return result


def ema(values: Array, n: int) -> Array:
    """Trung bình động hàm mũ, hệ số 2 / (n + 1)."""
    alpha = 2.0 / (n + 1)
    return _seeded(values, n, lambda last, value: last + alpha * (value - last))


def wilder(values: Array, n: int) -> Array:
    """Làm mượt của Wilder, hệ số 1 / n."""
    return _seeded(values, n, lambda last, value: (last * (n - 1) + value) / n)


def rolling(values: Array, n: int, reduce: Callable[..., Array]) -> Array:
    """`reduce` trên từng cửa sổ `n` dòng. Mỗi kết quả chỉ phụ thuộc đúng cửa sổ của nó."""
    result = np.full(len(values), np.nan)
    if len(values) >= n:
        result[n - 1 :] = reduce(sliding_window_view(values, n), axis=1)
    return result


def shift(values: Array, count: int = 1) -> Array:
    """Giá trị của `count` dòng trước (`count` > 0)."""
    result = np.full(len(values), np.nan)
    if len(values) > count:
        result[count:] = values[:-count]
    return result


def true_range(high: Array, low: Array, close: Array) -> Array:
    """Biên độ thực, tính cả khoảng cách tới giá đóng cửa phiên trước. Dòng đầu là `NaN`."""
    previous = shift(close)
    widest: Array = np.maximum.reduce([high - low, np.abs(high - previous), np.abs(low - previous)])
    return widest


def safe_divide(numerator: Array, denominator: Array, default: float) -> Array:
    """`numerator / denominator`; mẫu bằng 0 thì là `default`. `NaN` vẫn là `NaN`."""
    zero = denominator == 0
    result = np.full(np.broadcast_shapes(numerator.shape, denominator.shape), default)
    np.divide(numerator, denominator, out=result, where=~zero)
    result[np.isnan(numerator) | np.isnan(denominator)] = np.nan
    return result
