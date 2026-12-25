"""Khớp bộ hiệu chỉnh xác suất: nhiệt độ và độ lệch từng lớp (FR-032).

`p' = softmax(log p / nhiệt_độ + b)`, độ lệch của lớp đi ngang bằng 0. Hàm mất mát là log-loss, lồi
theo `(1/nhiệt_độ, b_tăng, b_giảm)`, nên phép lặp Newton luôn về cùng một nghiệm.
"""

import numpy as np

from stock_analysis.backtest.metrics_probability import (
    calibration_bins,
    expected_calibration_error,
)
from stock_analysis.backtest.training import CLASSES
from stock_analysis.core.learned import MIN_PROBABILITY, Calibration

# Giới hạn của nhiệt độ.
_COLDEST, _HOTTEST = 0.05, 20.0
# Lực kéo rất nhẹ về “không hiệu chỉnh”: giữ nghiệm hữu hạn khi thiếu hẳn một lớp.
_RIDGE = 1e-6
_NEUTRAL = np.array([1.0, 0.0, 0.0])
_STEPS = 100
_DIGITS = 10


def _logs(points: np.ndarray) -> np.ndarray:
    logs: np.ndarray = np.log(np.maximum(points, MIN_PROBABILITY))
    return logs


def _softmax(scores: np.ndarray) -> np.ndarray:
    parts = np.exp(scores - scores.max(axis=1, keepdims=True))
    found: np.ndarray = parts / parts.sum(axis=1, keepdims=True)
    return found


def calibrate_points(points: np.ndarray, calibration: Calibration | None) -> np.ndarray:
    """Bản theo bảng của `core.learned.apply_calibration`. `None` thì trả nguyên đầu vào."""
    if calibration is None:
        return points
    biases = np.array([calibration.bias_up, 0.0, calibration.bias_down])
    return _softmax(_logs(points) / calibration.temperature + biases)


def points_ece(truth: np.ndarray, points: np.ndarray) -> float | None:
    """ECE theo xác suất của lớp cao nhất, cùng cách chia nhóm với báo cáo backtest."""
    return expected_calibration_error(calibration_bins(truth, points, points.argmax(axis=1)))


def _minimize(features: np.ndarray, truth: np.ndarray, start: np.ndarray, free: int) -> np.ndarray:
    """Newton có thu bước. `features` có dạng (mẫu, lớp, 3); chỉ chỉnh các tham số từ vị trí
    `free` trở đi."""
    rows = np.arange(len(truth))
    observed = features[rows, truth]

    def loss(values: np.ndarray) -> float:
        chosen = _softmax(features @ values)[rows, truth]
        fit = -np.log(np.maximum(chosen, 1e-300)).mean()
        return float(fit + _RIDGE / 2 * ((values - _NEUTRAL) ** 2).sum())

    values = start.copy()
    current = loss(values)
    for _ in range(_STEPS):
        shares = _softmax(features @ values)
        means = np.einsum("nc,nck->nk", shares, features)
        gradient = (means - observed).mean(axis=0) + _RIDGE * (values - _NEUTRAL)
        if np.abs(gradient[free:]).max() < 1e-11:
            break
        second = np.einsum("nc,nck,ncl->kl", shares, features, features) - means.T @ means
        hessian = second / len(truth) + _RIDGE * np.eye(3)
        move = np.zeros(3)
        move[free:] = np.linalg.solve(hessian[free:, free:], gradient[free:])
        size = 1.0
        while size > 1e-10 and loss(values - size * move) > current:
            size /= 2
        if size <= 1e-10:
            break
        values = values - size * move
        current = loss(values)
    return values


def fit_calibration(
    points: np.ndarray, truth: np.ndarray, *, min_samples: int
) -> tuple[Calibration | None, str]:
    """Bộ hiệu chỉnh và câu nêu lý do. Dưới `min_samples` mẫu thì trả `None` kèm lý do."""
    if len(truth) < min_samples:
        return None, f"Chưa hiệu chỉnh xác suất: có {len(truth)} mẫu, cần {min_samples}"
    features = np.zeros((len(truth), len(CLASSES), 3))
    features[:, :, 0] = _logs(points)
    features[:, CLASSES.index("UP"), 1] = 1
    features[:, CLASSES.index("DOWN"), 2] = 1
    values = _minimize(features, truth, _NEUTRAL, 0)
    limited = float(np.clip(values[0], 1 / _HOTTEST, 1 / _COLDEST))
    if limited != values[0]:
        values = _minimize(features, truth, np.array([limited, 0.0, 0.0]), 1)
    temperature = float(np.clip(1 / values[0], _COLDEST, _HOTTEST))
    return (
        Calibration(
            temperature=round(temperature, _DIGITS),
            bias_up=round(float(values[1]), _DIGITS),
            bias_down=round(float(values[2]), _DIGITS),
        ),
        "",
    )
