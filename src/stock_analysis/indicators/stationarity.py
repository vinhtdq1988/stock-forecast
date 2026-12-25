"""Kiểm định tính dừng ADF tự cài bằng `numpy`, không có p-value.

Hồi quy `Δy_t = α + γ·y_{t−1} + Σ δ_i·Δy_{t−i} + ε`; thống kê là `γ / SE(γ)`. Giới hạn so với
`statsmodels` ghi ở `contracts/analysis-methods.md`.
"""

from collections.abc import Mapping

import numpy as np

# Giá trị tới hạn MacKinnon, hồi quy có hằng số, không xu thế, mẫu lớn.
MACKINNON: Mapping[str, float] = {"1%": -3.43, "5%": -2.86, "10%": -2.57}


def adf_statistic(values: np.ndarray, lags: int) -> float:
    """Thống kê ADF với số độ trễ cố định. Chuỗi quá ngắn hoặc hằng cho `NaN`."""
    difference = np.diff(values)
    rows = len(difference) - lags
    columns = 2 + lags
    if rows <= columns or np.isnan(values).any():
        return float("nan")
    target = difference[lags:]
    design = np.column_stack(
        [np.ones(rows), values[lags:-1]]
        + [difference[lags - i : len(difference) - i] for i in range(1, lags + 1)]
    )
    coefficients, _, rank, _ = np.linalg.lstsq(design, target, rcond=None)
    if rank < columns:
        return float("nan")
    residual = target - design @ coefficients
    variance = float(residual @ residual) / (rows - columns)
    covariance = variance * np.linalg.inv(design.T @ design)
    error = float(np.sqrt(covariance[1, 1]))
    return float(coefficients[1] / error) if error > 0 else float("nan")


def is_stationary(statistic: float, level: str = "5%") -> bool:
    """Dừng khi thống kê nhỏ hơn giá trị tới hạn; `NaN` là chưa kết luận được."""
    return bool(statistic < MACKINNON[level])
