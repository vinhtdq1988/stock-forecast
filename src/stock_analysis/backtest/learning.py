"""Học trọng số của từng phương pháp (FR-031, FR-033). Công thức ở `contracts/learning.md`.

Chỉ có hàm thuần trên mảng `numpy`: không đọc kho, không biết ai gọi. Ngày là số nguyên tăng dần;
nhãn là số theo thứ tự `CLASSES`; hướng tín hiệu là 1, 0 hoặc -1.
"""

import math
from collections.abc import Mapping
from dataclasses import dataclass

import numpy as np

from stock_analysis.backtest.metrics_probability import brier_rows
from stock_analysis.backtest.training import CLASSES
from stock_analysis.core.errors import StockAnalysisError

# Số mẫu giả cộng vào mỗi hướng, để hướng hiếm gặp không cho xác suất cực đoan.
_PRIOR = 10.0
_TOLERANCE = 1e-9
_DIGITS = 12


@dataclass(frozen=True)
class LearnedWeights:
    """`uniform`: không phương pháp nào hơn climatology nên về trọng số bằng nhau. `kept`: các
    phương pháp thiếu mẫu, giữ trọng số cũ."""

    weights: dict[str, float]
    uniform: bool
    kept: tuple[str, ...]


def _shares(truth: np.ndarray) -> np.ndarray:
    return np.bincount(truth, minlength=len(CLASSES)).astype(float)


def method_skill(
    days: np.ndarray, targets: np.ndarray, truth: np.ndarray, directions: np.ndarray
) -> float | None:
    """`1 − Brier(phương pháp) / Brier(climatology)`, chấm trên nửa sau của các ngày.

    Nửa đầu dùng để ước lượng; mẫu có ngày đáo hạn từ ngày chấm đầu tiên trở đi bị bỏ. Thiếu một
    trong hai phần thì trả `None`.
    """
    unique = np.unique(days)
    if len(unique) < 2:
        return None
    first = unique[len(unique) // 2]
    fit = (days < first) & (targets < first)
    score = days >= first
    if not fit.any():
        return None
    counts = _shares(truth[fit])
    climatology = counts / counts.sum()
    points = np.empty((int(score.sum()), len(CLASSES)))
    for direction in (1, 0, -1):
        seen = _shares(truth[fit & (directions == direction)])
        points[directions[score] == direction] = (seen + _PRIOR * climatology) / (
            seen.sum() + _PRIOR
        )
    actual = truth[score]
    base = float(brier_rows(actual, np.tile(climatology, (len(actual), 1))).mean())
    if base <= 0:  # phần chấm chỉ có một nhãn và climatology đoán chắc nhãn đó
        return 0.0
    return 1 - float(brier_rows(actual, points).mean()) / base


def _project(wanted: np.ndarray, low: np.ndarray, high: np.ndarray, total: float) -> np.ndarray:
    """Tìm `λ` để `Σ clip(wanted + λ, low, high) = total` bằng cách chia đôi khoảng."""
    if (low > high + _TOLERANCE).any() or not (
        low.sum() - _TOLERANCE <= total <= high.sum() + _TOLERANCE
    ):
        raise StockAnalysisError(
            "Không có bộ trọng số nào thỏa cùng lúc weight_bounds và max_weight_delta. Hãy nới "
            "một trong hai khóa ở mục learning, hoặc sửa trọng số ban đầu của các phương pháp",
            step="learn",
        )
    left, right = float((low - wanted).min()), float((high - wanted).max())
    for _ in range(200):
        middle = (left + right) / 2
        if np.clip(wanted + middle, low, high).sum() < total:
            left = middle
        else:
            right = middle
    found: np.ndarray = np.clip(wanted + right, low, high)
    return found


def normalized(weights: Mapping[str, float]) -> dict[str, float]:
    """Trọng số chia cho tổng, xếp theo tên. Tổng bằng 0 thì coi như bằng nhau."""
    total = math.fsum(weights.values())
    if total <= 0:
        return dict.fromkeys(sorted(weights), 1 / len(weights))
    return {name: weights[name] / total for name in sorted(weights)}


def learn_weights(
    skills: Mapping[str, float | None],
    parent: Mapping[str, float],
    *,
    shrinkage: float,
    bounds: tuple[float, float],
    max_delta: float,
) -> LearnedWeights:
    """Trọng số mới từ `skill`; `None` là phương pháp thiếu mẫu. `parent` là trọng số đang dùng."""
    old = normalized(parent)
    if len(old) == 1:
        return LearnedWeights(dict.fromkeys(old, 1.0), uniform=False, kept=())
    known = {name: value for name in old if (value := skills.get(name)) is not None}
    kept = tuple(name for name in old if name not in known)
    if not known:
        return LearnedWeights(old, uniform=False, kept=kept)

    # Phần còn lại sau khi các phương pháp thiếu mẫu giữ trọng số cũ.
    total = 1.0 if not kept else math.fsum(old[name] for name in known)
    equal = total / len(known)
    gains = np.array([max(0.0, value) for value in known.values()])
    uniform = not gains.any()
    if uniform:
        found = np.full(len(known), equal)
    else:
        wanted = (1 - shrinkage) * total * gains / gains.sum() + shrinkage * equal
        before = np.array([old[name] for name in known])
        found = _project(
            wanted,
            np.maximum(bounds[0], before - max_delta),
            np.minimum(bounds[1], before + max_delta),
            total,
        )
    learned = dict(zip(known, found, strict=True))
    weights = {
        name: round(float(learned[name]), _DIGITS) if name in learned else old[name] for name in old
    }
    return LearnedWeights(weights, uniform=uniform, kept=kept)
