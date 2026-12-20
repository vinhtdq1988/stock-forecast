"""Tỷ lệ đúng hướng, độ phủ và tỷ lệ nền (FR-030, F7.02).

Dự báo tăng hoặc giảm chỉ đúng khi nhãn thực trùng hướng đó; giá đi đúng chiều mà chưa vượt
ngưỡng là sai. Tỷ lệ nền là tần suất nhãn tăng và giảm trong cùng các dự báo, lấy trung bình
theo số dự báo tăng và giảm. Ba chỉ số luôn đi cùng nhau.
"""

import numpy as np

from stock_analysis.backtest.metrics_classification import number, ratio
from stock_analysis.backtest.training import CLASSES

_UP, _DOWN = CLASSES.index("UP"), CLASSES.index("DOWN")


def directional_arrays(confusion: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """`(độ phủ, tỷ lệ đúng hướng, tỷ lệ nền)` của một bảng hoặc một chồng bảng nhầm lẫn."""
    total = confusion.sum(axis=(-2, -1))
    up = confusion[..., :, _UP].sum(axis=-1)
    down = confusion[..., :, _DOWN].sum(axis=-1)
    directed = up + down
    hits = confusion[..., _UP, _UP] + confusion[..., _DOWN, _DOWN]
    true_up = confusion[..., _UP, :].sum(axis=-1)
    true_down = confusion[..., _DOWN, :].sum(axis=-1)
    base = ratio(up * true_up + down * true_down, total * directed)
    return ratio(directed, total), ratio(hits, directed), base


def directional(confusion: np.ndarray) -> dict[str, float | None]:
    """Chỉ số của một bảng. Không có dự báo tăng hoặc giảm thì “không tính được” (trống)."""
    coverage, hit_rate, base_rate = directional_arrays(confusion)
    return {
        "coverage": number(coverage),
        "hit_rate": number(hit_rate),
        "base_rate": number(base_rate),
        "diff": number(hit_rate - base_rate),
    }
