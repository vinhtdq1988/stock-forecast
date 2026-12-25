"""Mốc học lại và nhãn được phép dùng tại mỗi mốc (F7.01, `contracts/backtest-report.md`).

Phiên được đánh số theo lịch giao dịch. Mốc học cách nhau `refit_every` phiên, tính từ phiên
đầu của cửa sổ kiểm tra **đầu tiên trong cấu hình**, nên chọn chạy cửa sổ nào cũng không làm
đổi mốc. Tại mốc `T` chỉ dùng nhãn có phiên đích ≤ `T` trừ khoảng cách an toàn (`embargo`).

Nhãn viết bằng số theo thứ tự của `CLASSES`; -1 là chưa có.
"""

from bisect import bisect_left
from collections.abc import Mapping, Sequence
from datetime import date
from typing import Literal

import numpy as np
import pandas as pd

from stock_analysis.core.errors import StockAnalysisError
from stock_analysis.core.models import ForecastLabel

CLASSES: tuple[ForecastLabel, ...] = ("UP", "SIDEWAYS", "DOWN")
NO_LABEL = -1


def embargo_sessions(setting: int | Literal["auto"], horizons: Mapping[str, int]) -> int:
    """`auto` là khung dự báo dài nhất."""
    return max(horizons.values()) if setting == "auto" else setting


class TrainingSchedule:
    """`sessions` là mọi phiên từ đầu lịch sử đến ngày cắt dữ liệu, xếp tăng dần."""

    def __init__(self, sessions: Sequence[date], *, anchor: date, refit_every: int) -> None:
        self._positions = {day: number for number, day in enumerate(sessions)}
        self._anchor = bisect_left(sessions, anchor)
        self._every = refit_every

    def position(self, day: date) -> int:
        return self._positions[day]

    def refit_position(self, day: date) -> int:
        """Vị trí của mốc học gần nhất không sau `day`."""
        position = self.position(day)
        return position - (position - self._anchor) % self._every


def last_training_position(refit_position: int, *, horizon_sessions: int, embargo: int) -> int:
    """Phiên muộn nhất có nhãn được dùng: `as_of + N ≤ T − embargo`. Có thể âm."""
    return refit_position - embargo - horizon_sessions


def class_counts(codes: np.ndarray, last: int) -> np.ndarray:
    """Số nhãn mỗi lớp của các phiên từ đầu đến `last`, gồm cả `last`."""
    known = codes[: max(last + 1, 0)]
    return np.bincount(known[known >= 0], minlength=len(CLASSES))


def label_codes(labels: pd.Series, days: Sequence[date], sessions: Sequence[date]) -> np.ndarray:
    """Đặt nhãn của từng ngày có giá vào đúng vị trí phiên. Phiên không có giá là chưa có."""
    positions = {day: number for number, day in enumerate(sessions)}
    codes = np.full(len(sessions), NO_LABEL, dtype=np.int64)
    for day, label in zip(days, labels, strict=True):
        if label is not None and day in positions:
            codes[positions[day]] = CLASSES.index(label)
    return codes


def outside_locked(
    days: Sequence[date], targets: Sequence[date], locked: Sequence[tuple[date, date]]
) -> np.ndarray:
    """Mẫu nào có khoảng `[ngày dự báo, ngày đáo hạn]` không chạm cửa sổ khóa nào.

    `locked` là ngày đầu và ngày cuối (gồm cả hai) của từng cửa sổ còn khóa.
    """
    starts = np.array(days, dtype="datetime64[D]")
    ends = np.array(targets, dtype="datetime64[D]")
    kept = np.ones(len(starts), dtype=bool)
    for first, last in locked:
        kept &= (ends < np.datetime64(first)) | (starts > np.datetime64(last))
    return kept


def require_training(
    counts: np.ndarray, minimum: int, *, symbol: str, refit_day: date, horizon: str
) -> None:
    found = int(counts.sum())
    if found < minimum:
        raise StockAnalysisError(
            f"Chưa đủ dữ liệu để học khung {horizon} tại mốc {refit_day}: {found} nhãn, "
            f"cần min_train_sessions = {minimum}",
            symbol=symbol,
            date=refit_day,
            step="backtest",
        )
