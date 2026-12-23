"""Block bootstrap theo ngày chung và số mẫu hiệu dụng (R9).

Lấy lại có hoàn lại từng khối ngày liên tiếp (xoay vòng ở cuối chuỗi). Một mẫu là số lần mỗi
ngày được lấy; mọi mã, mô hình và baseline dùng chung các mẫu này, vì các mã tương quan cao.
"""

import math

import numpy as np


def block_weights(n_days: int, *, block: int, samples: int, seed: int) -> np.ndarray:
    """Bảng `(samples, n_days)`: ngày nào được lấy mấy lần. Mỗi mẫu có đúng `n_days` ngày."""
    weights = np.zeros((samples, n_days))
    if not n_days:
        return weights
    length = min(block, n_days)
    blocks = math.ceil(n_days / length)
    generator = np.random.default_rng(seed)
    starts = generator.integers(0, n_days, size=(samples, blocks))
    drawn = (starts[:, :, None] + np.arange(length)) % n_days
    drawn = drawn.reshape(samples, -1)[:, :n_days]
    for row, days in enumerate(drawn):
        weights[row] = np.bincount(days, minlength=n_days)
    return weights


def window_weights(n_days: int, window: int, block: int, samples: int, seed: int) -> np.ndarray:
    """Như `block_weights`, nhưng mỗi mẫu chỉ có đúng `window` ngày lấy từ `n_days` ngày.

    Dùng cho dải kỳ vọng của scorecard (F11.01): một cửa sổ 60 phiên của dự báo thật được so với
    các cửa sổ 60 phiên rút từ backtest. `window` lớn hơn `n_days` thì báo `ValueError`.
    """
    if window < 1:
        raise ValueError(f"window phải từ 1 trở lên, nhận {window}")
    if window > n_days:
        raise ValueError(f"Cửa sổ {window} ngày dài hơn số ngày hiện có ({n_days})")
    weights = np.zeros((samples, n_days))
    length = min(block, window)
    blocks = math.ceil(window / length)
    generator = np.random.default_rng(seed)
    starts = generator.integers(0, n_days, size=(samples, blocks))
    drawn = (starts[:, :, None] + np.arange(length)) % n_days
    drawn = drawn.reshape(samples, -1)[:, :window]
    for row, days in enumerate(drawn):
        weights[row] = np.bincount(days, minlength=n_days)
    return weights


def interval(values: np.ndarray, confidence: float) -> list[float] | None:
    """Khoảng tin cậy theo phân vị; mẫu không tính được (`NaN`) bị bỏ."""
    known = values[~np.isnan(values)]
    if not len(known):
        return None
    tail = (1 - confidence) / 2
    low, high = np.quantile(known, [tail, 1 - tail])
    return [float(low), float(high)]


def effective_sample_size(proportion: float, values: np.ndarray) -> float | None:
    """`p(1 − p) / SE²`, với `SE` là độ lệch chuẩn của tỷ lệ qua các mẫu bootstrap."""
    known = values[~np.isnan(values)]
    if math.isnan(proportion) or not len(known):
        return None
    variance = float(np.var(known))
    if variance <= 1e-18:
        return None
    return proportion * (1 - proportion) / variance
