"""Chỉ số phân lớp ba nhãn (F7.02).

Mọi chỉ số tính từ bảng nhầm lẫn: hàng là nhãn thực, cột là nhãn dự báo, theo thứ tự của
`training.CLASSES`. Các hàm nhận một bảng `(3, 3)` hoặc một chồng bảng `(..., 3, 3)`, để
bootstrap tính mọi mẫu trong một lần.
"""

import math
from typing import Any

import numpy as np

from stock_analysis.backtest.training import CLASSES


def confusion_matrix(truth: np.ndarray, predicted: np.ndarray) -> np.ndarray:
    """`predicted` là số của lớp `(n,)`, hoặc phần của từng lớp `(n, 3)`."""
    is_share = predicted.ndim == 2
    shares = predicted if is_share else np.eye(len(CLASSES))[predicted.astype(np.int64)]
    matrix = np.zeros((len(CLASSES), len(CLASSES)))
    np.add.at(matrix, truth.astype(np.int64), shares)
    return matrix


def ratio(part: Any, whole: Any) -> np.ndarray:
    """`part / whole`; `NaN` ở chỗ `whole` bằng 0."""
    part, whole = np.asarray(part, dtype=float), np.asarray(whole, dtype=float)
    result: np.ndarray = np.divide(
        part,
        whole,
        out=np.full(np.broadcast_shapes(part.shape, whole.shape), np.nan),
        where=whole != 0,
    )
    return result


def number(value: Any) -> float | None:
    """Đổi một kết quả thành số ghi được ra JSON: `NaN` thành trống."""
    found = float(value)
    return None if math.isnan(found) else found


def accuracy(confusion: np.ndarray) -> np.ndarray:
    hits = np.trace(confusion, axis1=-2, axis2=-1)
    return ratio(hits, confusion.sum(axis=(-2, -1)))


def balanced_accuracy(confusion: np.ndarray) -> np.ndarray:
    """Trung bình recall của các lớp có ít nhất một nhãn thực."""
    support = confusion.sum(axis=-1)
    recall = ratio(np.diagonal(confusion, axis1=-2, axis2=-1), support)
    present = support > 0
    return ratio(np.where(present, recall, 0.0).sum(axis=-1), present.sum(axis=-1))


def per_class(confusion: np.ndarray) -> dict[str, dict[str, float | None]]:
    """Precision, recall, F1 và số nhãn thực của từng lớp, cho một bảng."""
    result: dict[str, dict[str, float | None]] = {}
    for position, label in enumerate(CLASSES):
        hits = confusion[position, position]
        predicted, actual = confusion[:, position].sum(), confusion[position].sum()
        result[label] = {
            "precision": number(ratio(hits, predicted)),
            "recall": number(ratio(hits, actual)),
            "f1": number(ratio(2 * hits, predicted + actual)),
            "support": float(actual),
        }
    return result
