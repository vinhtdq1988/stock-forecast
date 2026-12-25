"""Đặc trưng của hai chuỗi giá (F4.06): sức mạnh tương đối, beta, tương quan.

Hàm thuần, **không** đăng ký như chỉ báo vì giao diện chỉ báo chỉ nhận một bảng giá.
"""

import numpy as np
import pandas as pd


def align_on_common_days(left: pd.DataFrame, right: pd.DataFrame) -> pd.DataFrame:
    """Giá đóng cửa của những ngày cả hai cùng có; cột `date`, `close`, `other`. Không điền."""
    joined = left[["date", "close"]].merge(
        right[["date", "close"]].rename(columns={"close": "other"}), on="date", how="inner"
    )
    return joined.sort_values("date").reset_index(drop=True)


def relative_strength(close: np.ndarray, other: np.ndarray, sessions: int) -> float:
    """Tỷ số tăng trưởng của `close` so với `other` trong `sessions` phiên, trừ 1."""
    if len(close) <= sessions:
        return float("nan")
    own = close[-1] / close[-1 - sessions]
    return float(own / (other[-1] / other[-1 - sessions]) - 1)


def _returns(close: np.ndarray, sessions: int) -> np.ndarray | None:
    if len(close) <= sessions:
        return None
    window = close[-sessions - 1 :]
    found: np.ndarray = np.diff(np.log(window))
    return found


def rolling_corr(close: np.ndarray, other: np.ndarray, sessions: int) -> float:
    """Tương quan lợi suất log của `sessions` phiên cuối."""
    own, reference = _returns(close, sessions), _returns(other, sessions)
    if own is None or reference is None or own.std() == 0 or reference.std() == 0:
        return float("nan")
    return float(np.corrcoef(own, reference)[0, 1])


def rolling_beta(close: np.ndarray, other: np.ndarray, sessions: int) -> float:
    """Beta của lợi suất log so với chuỗi tham chiếu trong `sessions` phiên cuối."""
    own, reference = _returns(close, sessions), _returns(other, sessions)
    if own is None or reference is None:
        return float("nan")
    centred = reference - reference.mean()
    spread = float(centred @ centred)
    return float((own - own.mean()) @ centred / spread) if spread > 0 else float("nan")
