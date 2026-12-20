"""Năm baseline (F7.03). Mỗi baseline chỉ dùng nhãn đã biết tại thời điểm của nó.

`counts` là số nhãn mỗi lớp trong tập học tại mốc học lại; `codes` là nhãn theo phiên. Lớp
viết bằng số theo `training.CLASSES`.
"""

import hashlib

import numpy as np

from stock_analysis.backtest.training import CLASSES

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
