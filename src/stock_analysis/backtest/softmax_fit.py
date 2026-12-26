"""Khớp hồi quy logistic ba lớp có phạt L2 bằng phép lặp Newton (spec 003, FR-005).

Lớp đi ngang làm gốc nên hệ số của nó luôn bằng 0. Hàm mất mát lồi và luôn bắt đầu từ 0, nên cùng
dữ liệu thì cùng nghiệm; không có bước ngẫu nhiên nào.
"""

from dataclasses import dataclass

import numpy as np

from stock_analysis.backtest.training import CLASSES

_BASE = CLASSES.index("SIDEWAYS")
_FREE = tuple(code for code in range(len(CLASSES)) if code != _BASE)
_TOLERANCE = 1e-9


@dataclass(frozen=True)
class SoftmaxFit:
    """`coefficients` có dạng (lớp, đặc trưng). Không hội tụ thì hai mảng rỗng, lý do ở `detail`."""

    converged: bool
    intercepts: np.ndarray
    coefficients: np.ndarray
    detail: str = ""


def _failed(detail: str) -> SoftmaxFit:
    return SoftmaxFit(False, np.empty(0), np.empty((0, 0)), detail)


def class_shares(scores: np.ndarray) -> np.ndarray:
    """Xác suất từng dòng từ bảng điểm (mẫu, lớp)."""
    parts = np.exp(scores - scores.max(axis=1, keepdims=True))
    found: np.ndarray = parts / parts.sum(axis=1, keepdims=True)
    return found


def fit_softmax(
    features: np.ndarray, truth: np.ndarray, *, l2: float, max_iterations: int = 50
) -> SoftmaxFit:
    """Cực tiểu hóa log-loss trung bình cộng `l2/2 · ‖hệ số‖²`; hệ số tự do không bị phạt.

    `features` nên đã chuẩn hóa để mức phạt như nhau với mọi đặc trưng.
    """
    count, width = features.shape
    if not np.isfinite(features).all():
        return _failed("Dữ liệu học có số không hữu hạn")
    design = np.column_stack([np.ones(count), features])
    observed = np.column_stack([truth == code for code in _FREE]).astype(float)
    penalty = np.full(width + 1, l2)
    penalty[0] = 0.0
    values = np.zeros((len(_FREE), width + 1))

    def scores(current: np.ndarray) -> np.ndarray:
        table = np.zeros((count, len(CLASSES)))
        table[:, _FREE] = design @ current.T
        return table

    def loss(current: np.ndarray) -> float:
        table = scores(current)
        top = table.max(axis=1)
        logs = np.log(np.exp(table - top[:, None]).sum(axis=1)) + top
        fit = (logs - table[np.arange(count), truth]).mean()
        return float(fit + (penalty * current**2).sum() / 2)

    now = loss(values)
    for _ in range(max_iterations):
        shares = class_shares(scores(values))[:, _FREE]
        gradient = ((shares - observed).T @ design) / count + penalty * values
        if np.abs(gradient).max() < _TOLERANCE:
            full = np.zeros((len(CLASSES), width + 1))
            full[list(_FREE)] = values
            return SoftmaxFit(True, full[:, 0], full[:, 1:])
        blocks = [
            [
                (design.T * (shares[:, i] * ((i == j) - shares[:, j]))) @ design / count
                + (np.diag(penalty) if i == j else 0.0)
                for j in range(len(_FREE))
            ]
            for i in range(len(_FREE))
        ]
        try:
            move = np.linalg.solve(np.block(blocks), gradient.ravel()).reshape(values.shape)
        except np.linalg.LinAlgError:
            return _failed("Khớp mô hình không hội tụ: hệ phương trình suy biến")
        size = 1.0
        while size > 1e-10 and loss(values - size * move) > now + 1e-15:
            size /= 2
        if size <= 1e-10:
            break
        values = values - size * move
        now = loss(values)
    return _failed(f"Khớp mô hình không hội tụ sau {max_iterations} vòng lặp")
