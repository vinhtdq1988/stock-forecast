"""Sinh chuỗi giá giả cho test. Cùng tham số luôn cho cùng kết quả.

Mỗi hàm trả về bảng có chỉ mục `date` (thứ Hai đến thứ Sáu, không xét ngày lễ) và các cột
`open`, `high`, `low`, `close` (đồng), `volume`. Bốn mức giá luôn hợp lệ: `low` nhỏ nhất,
`high` lớn nhất.
"""

from datetime import date

import numpy as np
import pandas as pd

DEFAULT_START = date(2020, 1, 1)
DEFAULT_SEED = 20261219
BASE_PRICE = 20_000.0
BASE_VOLUME = 1_000_000


def rising(n: int = 300, *, step: float = 0.003, seed: int = DEFAULT_SEED) -> pd.DataFrame:
    """Giá đóng cửa tăng ở mọi phiên, trung bình `step` mỗi phiên."""
    return _from_returns(_one_way_returns(n, step, seed), seed)


def falling(n: int = 300, *, step: float = 0.003, seed: int = DEFAULT_SEED) -> pd.DataFrame:
    """Giá đóng cửa giảm ở mọi phiên, trung bình `step` mỗi phiên."""
    return _from_returns(-_one_way_returns(n, step, seed), seed)


def sideways(n: int = 300, *, width: float = 0.02, seed: int = DEFAULT_SEED) -> pd.DataFrame:
    """Giá đóng cửa dao động quanh `BASE_PRICE`, không lệch quá `width`."""
    return _from_close(_range_close(n, width, seed), seed)


def squeeze_breakout(
    n: int = 300,
    *,
    squeeze: int = 40,
    after: int = 5,
    direction: int = 1,
    jump: float = 0.05,
    seed: int = DEFAULT_SEED,
) -> pd.DataFrame:
    """Đi ngang, rồi đi ngang rất hẹp trong `squeeze` phiên, rồi phá vỡ.

    Phiên phá vỡ là phiên thứ `after` tính từ cuối: giá đổi `jump` theo `direction` (1 là
    tăng, -1 là giảm) và khối lượng gấp ba. Các phiên sau đó giữ quanh mức giá mới.
    """
    if direction not in (1, -1):
        raise ValueError(f"direction phải là 1 hoặc -1, nhận {direction}")
    wide = n - squeeze - after
    if min(wide, squeeze, after) < 1:
        raise ValueError(f"n={n} không đủ cho squeeze={squeeze} và after={after}")
    quiet = _range_close(squeeze + after, 0.002, seed + 1)
    quiet[squeeze:] *= 1 + direction * jump
    bars = _from_close(
        np.concatenate([_range_close(wide, 0.03, seed), quiet]),
        seed,
        spread=np.concatenate([np.full(wide, 0.01), np.full(squeeze + after, 0.001)]),
    )
    bars.iloc[-after, bars.columns.get_loc("volume")] *= 3
    return bars


def zero_volume(n: int = 300, *, streak: int = 10, seed: int = DEFAULT_SEED) -> pd.DataFrame:
    """Đi ngang, trong đó `streak` phiên cuối không có giao dịch và giá đứng yên."""
    if not 1 <= streak < n:
        raise ValueError(f"streak phải từ 1 đến {n - 1}, nhận {streak}")
    bars = sideways(n, seed=seed)
    prices = ["open", "high", "low", "close"]
    bars.loc[bars.index[-streak:], prices] = bars["close"].iloc[-streak - 1]
    bars.loc[bars.index[-streak:], "volume"] = 0
    return bars


def constant_price(n: int = 300, *, price: float = BASE_PRICE) -> pd.DataFrame:
    """Bốn mức giá bằng nhau ở mọi phiên, khối lượng không đổi."""
    flat = np.full(n, price)
    return _frame(flat, flat, flat, flat, np.full(n, BASE_VOLUME))


def _one_way_returns(n: int, step: float, seed: int) -> np.ndarray:
    return step * np.random.default_rng(seed).uniform(0.5, 1.5, n)


def _range_close(n: int, width: float, seed: int) -> np.ndarray:
    return BASE_PRICE * (1 + np.random.default_rng(seed).uniform(-width, width, n))


def _from_returns(returns: np.ndarray, seed: int) -> pd.DataFrame:
    return _from_close(BASE_PRICE * np.cumprod(1 + returns), seed)


def _from_close(
    close: np.ndarray, seed: int, *, spread: float | np.ndarray = 0.005
) -> pd.DataFrame:
    """Thêm giá mở cửa (bằng giá đóng cửa phiên trước), bóng nến và khối lượng."""
    rng = np.random.default_rng(seed + 1_000)
    n = len(close)
    open_ = np.concatenate([close[:1], close[:-1]])
    high = np.maximum(open_, close) * (1 + spread * rng.uniform(0, 1, n))
    low = np.minimum(open_, close) * (1 - spread * rng.uniform(0, 1, n))
    volume = (BASE_VOLUME * rng.uniform(0.8, 1.2, n)).astype(np.int64)
    return _frame(open_, high, low, close, volume)


def _frame(
    open_: np.ndarray, high: np.ndarray, low: np.ndarray, close: np.ndarray, volume: np.ndarray
) -> pd.DataFrame:
    index = pd.bdate_range(DEFAULT_START, periods=len(close), name="date")
    return pd.DataFrame(
        {"open": open_, "high": high, "low": low, "close": close, "volume": volume}, index=index
    )
