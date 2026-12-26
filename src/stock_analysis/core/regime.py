"""Nhận diện chế độ thị trường từ chỉ số chung (spec 003, FR-011, F6.07).

Chế độ của ngày D chỉ phụ thuộc các phiên không sau D. Biến động cao so với một năm gần nhất được
xét trước, rồi mới tới xu hướng. Độ rộng thị trường chỉ được dùng khi nơi gọi đưa vào số liệu toàn
sàn; hàm ở đây không nhận giá từng mã, nên không thể tính độ rộng từ 5 mã pilot.
"""

from bisect import bisect_right
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from typing import Annotated

import numpy as np
import pandas as pd
from pydantic import Field

from stock_analysis.config.schema import FrozenModel
from stock_analysis.core.models import REGIMES, Regime

__all__ = ["REGIMES", "Regime", "RegimeHistory", "RegimeParams", "detect_regime", "regime_history"]


class RegimeParams(FrozenModel):
    """Cách nhận diện chế độ.

    Biến động là độ lệch chuẩn lợi suất của `volatility_sessions` phiên; cao khi vượt phân vị
    `high_volatility` của `history_sessions` giá trị gần nhất. Xu hướng là chênh lệch giữa giá đóng
    cửa và trung bình `trend_sessions` phiên; trong khoảng ±`trend_band` là đi ngang.
    """

    volatility_sessions: Annotated[int, Field(ge=5)] = 20
    history_sessions: Annotated[int, Field(ge=20)] = 250
    high_volatility: Annotated[float, Field(gt=0, lt=1)] = 0.9
    trend_sessions: Annotated[int, Field(ge=5)] = 50
    trend_band: Annotated[float, Field(ge=0, lt=1)] = 0.02

    @property
    def lookback(self) -> int:
        """Số phiên ít nhất của chỉ số để biết được chế độ."""
        return max(self.volatility_sessions + self.history_sessions, self.trend_sessions)


@dataclass(frozen=True)
class RegimeHistory:
    """Chế độ của từng phiên có chỉ số; `None` là chưa đủ lịch sử."""

    days: Sequence[date]
    regimes: Sequence[Regime | None]

    def at(self, day: date) -> Regime | None:
        """Chế độ tại phiên gần nhất không sau `day`."""
        position = bisect_right(self.days, day) - 1
        return self.regimes[position] if position >= 0 else None


def _regime(trend: float, band: float, breadth: float | None) -> Regime:
    # Đa số mã đi ngược chỉ số thì chưa coi là xu hướng chung của thị trường.
    if trend > band and (breadth is None or breadth >= 0.5):
        return "trending_up"
    if trend < -band and (breadth is None or breadth <= 0.5):
        return "trending_down"
    return "ranging"


def regime_history(
    index_bars: pd.DataFrame, params: RegimeParams, *, breadth: Mapping[date, float] | None = None
) -> RegimeHistory:
    """Chế độ của mọi phiên trong `index_bars` (cột `date`, `close`, xếp theo ngày).

    `breadth` là tỷ lệ mã tăng trên toàn sàn theo ngày. Không có nguồn thì bỏ thành phần này.
    """
    days = [pd.Timestamp(value).date() for value in index_bars["date"]]
    close = index_bars["close"].to_numpy("float64")
    found: list[Regime | None] = [None] * len(days)
    first = params.lookback
    if len(days) <= first:
        return RegimeHistory(days, found)
    view = np.lib.stride_tricks.sliding_window_view
    # Tính trọn từng cửa sổ, không cộng dồn, nên cắt bớt lịch sử cũ không đổi kết quả.
    spread = view(np.diff(np.log(close)), params.volatility_sessions).std(axis=1)
    limits = np.quantile(view(spread, params.history_sessions), params.high_volatility, axis=1)
    means = view(close, params.trend_sessions).mean(axis=1)
    known = breadth or {}
    for position in range(first, len(days)):
        now = spread[position - params.volatility_sessions]
        limit = limits[position - params.volatility_sessions - params.history_sessions + 1]
        trend = close[position] / means[position - params.trend_sessions + 1] - 1
        found[position] = (
            "high_vol"
            if now > limit
            else _regime(float(trend), params.trend_band, known.get(days[position]))
        )
    return RegimeHistory(days, found)


def detect_regime(
    index_bars: pd.DataFrame,
    as_of: date,
    params: RegimeParams,
    *,
    breadth: Mapping[date, float] | None = None,
) -> Regime | None:
    """Chế độ tại `as_of`; `None` khi chưa đủ lịch sử. Dữ liệu sau `as_of` không được đọc."""
    known = index_bars[index_bars["date"] <= pd.Timestamp(as_of)]
    return regime_history(known.iloc[-(params.lookback + 1) :], params, breadth=breadth).at(as_of)
