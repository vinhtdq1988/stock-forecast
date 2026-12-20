"""Chỉ số trên điểm ba lớp: Brier, log-loss, ECE và biểu đồ độ tin cậy (F7.02).

Điểm tin cậy của Phase 1 chưa được hiệu chỉnh, nên các chỉ số này chỉ để tham khảo. Nhóm
theo điểm của lớp cao nhất, không theo `forecasts.confidence` đã bị chặn trên.
"""

from typing import Any

import numpy as np

from stock_analysis.backtest.training import CLASSES

# Log-loss chặn điểm trong khoảng này để không ra vô cực (R15).
EPSILON = 1e-6
_BINS = 10
# Sai số khi xếp nhóm, để 0,5 lưu thành 0,4999999 vẫn vào nhóm 0,5–0,6.
_TOLERANCE = 1e-9


def brier_rows(truth: np.ndarray, points: np.ndarray) -> np.ndarray:
    """Brier đa lớp của từng dự báo."""
    target = np.eye(len(CLASSES))[truth]
    distances: np.ndarray = ((points - target) ** 2).sum(axis=1)
    return distances


def log_loss_rows(truth: np.ndarray, points: np.ndarray) -> np.ndarray:
    chosen = points[np.arange(len(truth)), truth]
    losses: np.ndarray = -np.log(np.clip(chosen, EPSILON, 1 - EPSILON))
    return losses


def calibration_bins(
    truth: np.ndarray, points: np.ndarray, predicted: np.ndarray
) -> list[dict[str, Any]]:
    """Các nhóm rộng 0,1 có dự báo: điểm trung bình của lớp cao nhất và tỷ lệ đúng."""
    top = points.max(axis=1)
    index = np.minimum((top * _BINS + _TOLERANCE).astype(np.int64), _BINS - 1)
    correct = predicted == truth
    bins = []
    for number in np.unique(index):
        chosen = index == number
        bins.append(
            {
                "low": int(number) / _BINS,
                "high": (int(number) + 1) / _BINS,
                "n": int(chosen.sum()),
                "confidence": float(top[chosen].mean()),
                "accuracy": float(correct[chosen].mean()),
            }
        )
    return bins


def expected_calibration_error(bins: list[dict[str, Any]]) -> float | None:
    """Sai lệch trung bình giữa điểm tin cậy và tỷ lệ đúng, tính theo số dự báo của nhóm."""
    total = sum(item["n"] for item in bins)
    if not total:
        return None
    return float(
        sum(item["n"] * abs(item["accuracy"] - item["confidence"]) for item in bins) / total
    )
