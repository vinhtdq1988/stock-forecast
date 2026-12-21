"""Năm baseline (F7.03). Mỗi baseline chỉ dùng nhãn đã biết tại thời điểm của nó.

`counts` là số nhãn mỗi lớp trong tập học tại mốc học lại; `codes` là nhãn theo phiên. Lớp
viết bằng số theo `training.CLASSES`.
"""

import hashlib
from dataclasses import dataclass

import numpy as np

from stock_analysis.backtest.training import CLASSES
from stock_analysis.core.models import ForecastLabel

BASELINES = ("random", "majority", "persistence", "buy_hold", "climatology")
_UP, _SIDEWAYS, _DOWN = range(len(CLASSES))
# Khi hai lớp bằng nhau, lớp đứng trước được chọn.
_TIE_ORDER = (_SIDEWAYS, _UP, _DOWN)


def majority(counts: np.ndarray) -> int:
    """Lớp phổ biến nhất trong tập học."""
    return max(_TIE_ORDER, key=lambda code: counts[code])


def buy_hold() -> int:
    """Nắm giữ: luôn dự báo tăng."""
    return _UP


def climatology(counts: np.ndarray) -> np.ndarray:
    """Tần suất của từng lớp trong tập học; là mốc so sánh cho Brier."""
    frequencies: np.ndarray = counts / counts.sum()
    return frequencies


def persistence(codes: np.ndarray, position: int, horizon_sessions: int) -> int:
    """Nhãn mới nhất đã biết tại phiên `position`: phiên đích của nó không sau `position`."""
    for earlier in range(position - horizon_sessions, -1, -1):
        if codes[earlier] >= 0:
            return int(codes[earlier])
    return _SIDEWAYS


def random_shares(counts: np.ndarray, *, draws: int, seed: int, key: str) -> np.ndarray:
    """Phần của mỗi lớp trong `draws` lượt đoán ngẫu nhiên theo phân phối của tập học.

    Độ chính xác cân bằng là hàm tuyến tính của các phần này, nên tính trên chúng bằng đúng
    trung bình của `draws` lượt. `key` (mã, khung, ngày) cùng `seed` quyết định kết quả, nên
    thứ tự chạy không ảnh hưởng.
    """
    digest = hashlib.sha256(f"{seed}|{key}".encode()).digest()
    generator = np.random.default_rng(int.from_bytes(digest[:16]))
    shares: np.ndarray = generator.multinomial(draws, climatology(counts)) / draws
    return shares


@dataclass(frozen=True)
class DayBaselines:
    """Năm baseline của một (mã, khung, ngày).

    `climatology` và `random` là phần của từng lớp theo thứ tự `CLASSES`. `climatology_label`
    là lớp phổ biến nhất, bằng `majority`.
    """

    majority: ForecastLabel
    buy_hold: ForecastLabel
    persistence: ForecastLabel
    climatology_label: ForecastLabel
    climatology: tuple[float, float, float]
    random: tuple[float, float, float]

    def labels(self) -> dict[str, ForecastLabel]:
        """Baseline có nhãn dự báo (mọi baseline trừ `random`)."""
        return {
            "majority": self.majority,
            "buy_hold": self.buy_hold,
            "persistence": self.persistence,
            "climatology": self.climatology_label,
        }


def day_baselines(
    counts: np.ndarray,
    codes: np.ndarray,
    position: int,
    horizon_sessions: int,
    *,
    draws: int,
    seed: int,
    key: str,
) -> DayBaselines:
    """Gom khối tính baseline của một ngày; dùng chung cho backtest và chấm điểm thật.

    `counts` là số nhãn mỗi lớp của tập học, `codes` là nhãn theo phiên, `position` là phiên
    của ngày dự báo.
    """
    usual = CLASSES[majority(counts)]
    frequencies = climatology(counts)
    shares = random_shares(counts, draws=draws, seed=seed, key=key)
    return DayBaselines(
        majority=usual,
        buy_hold=CLASSES[buy_hold()],
        persistence=CLASSES[persistence(codes, position, horizon_sessions)],
        climatology_label=usual,
        climatology=(float(frequencies[0]), float(frequencies[1]), float(frequencies[2])),
        random=(float(shares[0]), float(shares[1]), float(shares[2])),
    )
