"""Kiểm định tuần tự CUSUM: phát hiện mô hình kém dần mà vẫn được xem mỗi ngày (spec 003, FR-018).

Mỗi phiên cộng dồn phần kém hơn mức tham chiếu, về 0 khi tốt trở lại, và báo khi vượt ngưỡng.
Ngưỡng tìm bằng mô phỏng để số phiên trung bình giữa hai báo động giả đạt mức yêu cầu. Mô phỏng
lấy lại từng khối ngày liền nhau, vì sai số các ngày gần nhau có liên quan. Hàm thuần, không đọc
kho.
"""

import math

import numpy as np
from pydantic import Field

from stock_analysis.core.models import Model

# Ít phiên hơn mức này thì trung bình và độ lệch chuẩn tham chiếu quá thô.
MIN_REFERENCE_SESSIONS = 100
# Phần kém hơn được bỏ qua mỗi phiên, tính theo độ lệch chuẩn. Phù hợp nhất để bắt mức kém thêm
# khoảng gấp đôi số này.
SLACK = 0.25
_PATHS = 500
# Mỗi chuỗi mô phỏng dài gấp mấy lần mức yêu cầu.
_LENGTH = 4
_STEPS = 40


class SequentialReference(Model):
    """Mức tham chiếu và ngưỡng của một chuỗi. `target` là số phiên yêu cầu giữa hai báo động giả
    của riêng chuỗi này; `sessions` là số phiên của dữ liệu tham chiếu."""

    mean: float = Field(allow_inf_nan=False)
    sd: float = Field(gt=0, allow_inf_nan=False)
    slack: float = Field(ge=0, allow_inf_nan=False)
    limit: float = Field(gt=0, allow_inf_nan=False)
    target: int = Field(gt=0)
    sessions: int = Field(gt=0)

    def path(self, values: np.ndarray) -> np.ndarray:
        """CUSUM của `values` sau từng phiên."""
        return cusum(values, mean=self.mean, sd=self.sd, slack=self.slack)


def cusum(values: np.ndarray, *, mean: float, sd: float, slack: float) -> np.ndarray:
    """`S = max(0, S trước + (x − mean) / sd − slack)`, bắt đầu từ 0."""
    found = np.empty(len(values))
    running = 0.0
    for position, value in enumerate(values):
        running = max(0.0, running + (float(value) - mean) / sd - slack)
        found[position] = running
    return found


def mean_run_length(peaks: np.ndarray, limit: float) -> float:
    """Số phiên trung bình tới lúc báo động: tổng số phiên quan sát chia số báo động.

    `peaks` là giá trị lớn nhất tới từng phiên của mỗi chuỗi (mỗi dòng một chuỗi). Cách tính này
    dùng được cả chuỗi hết dữ liệu mà chưa báo động.
    """
    crossed = peaks[:, -1] >= limit
    alarms = int(crossed.sum())
    observed = int((peaks < limit).sum()) + alarms
    return observed / alarms if alarms else math.inf


def _simulated_peaks(
    steps: np.ndarray, *, length: int, block: int, generator: np.random.Generator
) -> np.ndarray:
    """Giá trị lớn nhất tới từng phiên của CUSUM trên các chuỗi ghép từ khối ngày."""
    size = min(block, len(steps))
    starts = generator.integers(0, len(steps), size=(_PATHS, math.ceil(length / size)))
    days = (starts[:, :, None] + np.arange(size)) % len(steps)
    drawn = steps[days.reshape(_PATHS, -1)[:, :length]]
    running, top = np.zeros(_PATHS), np.zeros(_PATHS)
    peaks = np.empty((_PATHS, length))
    for day in range(length):
        running = np.maximum(running + drawn[:, day], 0)
        top = np.maximum(top, running)
        peaks[:, day] = top
    return peaks


def build_sequential(
    values: np.ndarray, *, target: int, block: int, seed: int
) -> SequentialReference | None:
    """Ngưỡng nhỏ nhất có số phiên trung bình giữa hai báo động giả từ `target` trở lên.

    `values` là chuỗi tham chiếu theo ngày. Quá ngắn hoặc không đổi thì trả `None`.
    """
    if len(values) < MIN_REFERENCE_SESSIONS:
        return None
    mean, sd = float(np.mean(values)), float(np.std(values, ddof=1))
    if sd <= 1e-12:
        return None
    peaks = _simulated_peaks(
        (values - mean) / sd - SLACK,
        length=_LENGTH * target,
        block=block,
        generator=np.random.default_rng(seed),
    )
    low, high = 0.0, float(peaks.max()) + 1.0
    for _ in range(_STEPS):
        middle = (low + high) / 2
        if mean_run_length(peaks, middle) >= target:
            high = middle
        else:
            low = middle
    return SequentialReference(
        mean=mean, sd=sd, slack=SLACK, limit=high, target=target, sessions=len(values)
    )
