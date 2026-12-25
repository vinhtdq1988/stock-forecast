"""Kiểm định ý nghĩa thống kê (FR-028): bootstrap cặp, hoán vị khối và hiệu chỉnh Holm.

Hàm thuần, chỉ dùng `numpy`, seed truyền vào. Mọi kiểm định dùng chung một quy tắc đếm
`p = (1 + đếm) / (B + 1)`, nên `p` không bao giờ bằng 0.
"""

import math
from collections.abc import Sequence

import numpy as np

from stock_analysis.backtest.bootstrap import block_weights

_CLASSES = 3


def day_weights(n_days: int, *, block: int, samples: int, seed: int) -> np.ndarray:
    """Bảng `(samples, n_days)`: ngày nào được lấy mấy lần. Mọi biến thể phải dùng chung bảng này
    để hiệu số cặp có khoảng tin cậy hẹp và để 5 mã luôn được lấy cùng ngày."""
    return block_weights(n_days, block=block, samples=samples, seed=seed)


def mean_difference_samples(per_day: np.ndarray, weights: np.ndarray) -> np.ndarray:
    """Trung bình có trọng số của hiệu số theo ngày, một giá trị cho mỗi mẫu bootstrap."""
    totals = weights.sum(axis=1)
    found: np.ndarray = np.full(len(weights), np.nan)
    np.divide(weights @ per_day, totals, out=found, where=totals > 0)
    return found


def paired_bootstrap_p(samples: np.ndarray) -> float:
    """`p` một phía cho H0 “hiệu số ≤ 0”, từ hiệu số của từng mẫu bootstrap.

    `samples` là hiệu số (biến thể trừ đối chứng) tính trên cùng bộ trọng số ngày. Mẫu không
    tính được (`NaN`) bị bỏ. `p = (1 + số mẫu có hiệu số ≤ 0) / (B + 1)`.
    """
    known = samples[~np.isnan(samples)]
    return (1 + int((known <= 0).sum())) / (len(known) + 1)


def block_permutations(n_days: int, *, block: int, permutations: int, seed: int) -> np.ndarray:
    """Bảng `(permutations, n_days)`: chỉ số ngày sau khi xáo trộn các khối liên tiếp.

    Cùng một ánh xạ dùng cho mọi mã, nên quan hệ giữa các mã không bị phá.
    """
    if block < 1:
        raise ValueError(f"Độ dài khối phải từ 1 trở lên, nhận {block}")
    pieces = [np.arange(start, min(start + block, n_days)) for start in range(0, n_days, block)]
    generator = np.random.default_rng(seed)
    mapping = np.empty((permutations, n_days), dtype=np.int64)
    for row in range(permutations):
        order = generator.permutation(len(pieces))
        mapping[row] = np.concatenate([pieces[index] for index in order])
    return mapping


def _balanced_accuracy(predicted: np.ndarray, actual: np.ndarray) -> float:
    """Trung bình recall của các lớp có mặt; cặp có nhãn thiếu (số âm) bị bỏ."""
    valid = actual >= 0
    recalls = []
    for label in range(_CLASSES):
        truth = valid & (actual == label)
        total = int(truth.sum())
        if total:
            recalls.append(int((truth & (predicted == label)).sum()) / total)
    return float(np.mean(recalls)) if recalls else math.nan


def block_permutation_p(
    predicted: np.ndarray,
    actual: np.ndarray,
    *,
    block: int,
    horizon: int,
    permutations: int,
    seed: int,
) -> float:
    """`p` một phía của độ chính xác cân bằng so với nhãn bị hoán vị theo khối ngày.

    `predicted` và `actual` có dạng `(ngày, mã)`, giá trị 0, 1, 2 (nhãn thiếu ghi số âm). Nhãn của
    hai ngày liền kề dùng chung `horizon − 1` phiên giá, nên khối không được ngắn hơn khung:
    xáo trộn từng ngày sẽ phá sự chồng lấn đó và làm `p` quá lạc quan.
    """
    if block < horizon:
        raise ValueError(f"Độ dài khối ({block}) không được ngắn hơn khung ({horizon} phiên)")
    if predicted.shape != actual.shape:
        raise ValueError("predicted và actual phải cùng dạng")
    observed = _balanced_accuracy(predicted, actual)
    if math.isnan(observed):
        return 1.0
    mapping = block_permutations(len(actual), block=block, permutations=permutations, seed=seed)
    at_least = 0
    for row in mapping:
        shuffled = _balanced_accuracy(predicted, actual[row])
        at_least += shuffled >= observed
    return (1 + at_least) / (permutations + 1)


def holm(p_values: Sequence[float]) -> list[float]:
    """`p` đã hiệu chỉnh Holm–Bonferroni, giữ thứ tự đầu vào, chặn ở 1.

    Xếp `p` tăng dần, nhân `p` thứ `i` với `m − i + 1` rồi lấy giá trị lớn nhất tính đến đó để
    không giảm theo thứ hạng.
    """
    count = len(p_values)
    order = sorted(range(count), key=lambda index: p_values[index])
    adjusted = [0.0] * count
    running = 0.0
    for rank, index in enumerate(order):
        running = max(running, min(1.0, (count - rank) * p_values[index]))
        adjusted[index] = running
    return adjusted
