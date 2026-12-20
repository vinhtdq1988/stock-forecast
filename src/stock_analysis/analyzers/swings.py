"""Đỉnh và đáy đã xác nhận.

Đỉnh tại dòng `i` cao hơn mọi giá trong `window` dòng trước và không thấp hơn giá nào trong
`window` dòng sau. Vì cần đủ `window` dòng sau, đỉnh chỉ xuất hiện khi đã được xác nhận: chạy
trên chuỗi cắt tại *t* không bao giờ thấy đỉnh cần dữ liệu sau *t*.
"""

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view


def swing_highs(values: np.ndarray, window: int) -> list[int]:
    """Vị trí các đỉnh đã xác nhận, cũ nhất trước."""
    if len(values) < 2 * window + 1:
        return []
    frames = sliding_window_view(values, 2 * window + 1)
    middle = frames[:, window]
    peaks = (middle > frames[:, :window].max(axis=1)) & (
        middle >= frames[:, window + 1 :].max(axis=1)
    )
    return [int(position) + window for position in np.flatnonzero(peaks)]


def swing_lows(values: np.ndarray, window: int) -> list[int]:
    """Vị trí các đáy đã xác nhận, cũ nhất trước."""
    return swing_highs(-values, window)
