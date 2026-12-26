"""Học trọng số riêng cho từng chế độ thị trường (spec 003, FR-011).

Mỗi chế độ học bằng đúng công thức của trọng số chung (`backtest/learning.py`), trên các mẫu có ngày
dự báo thuộc chế độ đó. Chế độ thiếu mẫu không có trong kết quả, nên khi dùng sẽ lấy trọng số chung.
"""

from collections.abc import Mapping, Sequence

import numpy as np

from stock_analysis.backtest.learning import learn_weights, method_skill
from stock_analysis.config.schema import LearningConfig
from stock_analysis.core.models import REGIMES, Regime


def learn_regime_weights(
    regimes: Sequence[Regime | None],
    days: np.ndarray,
    targets: np.ndarray,
    truth: np.ndarray,
    directions: Mapping[str, np.ndarray],
    *,
    common: Mapping[str, float],
    sessions: int,
    learning: LearningConfig,
    min_effective: float,
) -> tuple[dict[str, dict[str, float]], list[str]]:
    """Trọng số của các chế độ đủ mẫu, và ghi chú về các chế độ phải dùng trọng số chung.

    Các mảng cùng độ dài, một phần tử cho mỗi mẫu. `common` là trọng số chung vừa học, cũng là điểm
    xuất phát của từng chế độ. `sessions` là số phiên của khung dự báo.
    """
    labels = np.array([regime or "" for regime in regimes], dtype=object)
    found: dict[str, dict[str, float]] = {}
    notes = []
    for regime in REGIMES:
        own = labels == regime
        effective = len(np.unique(days[own])) / sessions
        if effective < min_effective:
            notes.append(
                f"Chế độ {regime}: dùng trọng số chung, có {effective:.1f} mẫu hiệu dụng, "
                f"cần {min_effective:g}"
            )
            continue
        skills = {
            name: method_skill(days[own], targets[own], truth[own], values[own])
            if int((values[own] != 0).sum()) >= learning.min_samples
            else None
            for name, values in directions.items()
        }
        found[regime] = learn_weights(
            skills,
            common,
            shrinkage=learning.shrinkage,
            bounds=learning.weight_bounds,
            max_delta=learning.max_weight_delta,
        ).weights
    return found, notes
