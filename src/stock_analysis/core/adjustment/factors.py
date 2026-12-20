"""Hệ số điều chỉnh giá và khối lượng theo sự kiện doanh nghiệp (F3.03).

Mọi sự kiện của một mã trong cùng ngày gộp thành **một** hệ số cho các phiên trước ngày đó:

    f = (P − D + Σ r_q·S) / (P × (1 + R))

`P` là giá đóng cửa phiên liền trước, `D` tổng cổ tức tiền, `R` tổng tỷ lệ của mọi sự kiện làm
thay đổi số cổ phiếu, `r_q` và `S` là tỷ lệ và giá phát hành của từng đợt quyền mua. Không nhân
các hệ số riêng lẻ của cùng một ngày. Sự kiện suy ra đã có sẵn hệ số và không đổi khối lượng.

`ADJUSTMENT_VERSION` bao trùm việc suy ra và hợp nhất sự kiện, quy đổi phiên thiếu và điều
chỉnh giá. Đổi logic ở một trong các bước đó thì tăng số này.
"""

from collections.abc import Callable, Collection, Sequence
from dataclasses import dataclass
from datetime import date
from math import prod

import numpy as np

from stock_analysis.core.errors import SourceDataError
from stock_analysis.core.models import CorporateAction

ADJUSTMENT_VERSION = "adjustment@1"


@dataclass(frozen=True)
class PreviousSession:
    """Giá đóng cửa của phiên liền trước một ngày sự kiện.

    `adjusted` đúng khi phiên đó không có giá gốc, nên `close` là giá điều chỉnh của nguồn.
    """

    close: float
    adjusted: bool = False


@dataclass(frozen=True)
class DayFactor:
    """Hệ số của một ngày sự kiện, áp cho mọi phiên trước `ex_date`."""

    ex_date: date
    price: float
    volume: float


def day_factors(
    actions: Collection[CorporateAction],
    previous_close: Callable[[date], PreviousSession | None],
) -> list[DayFactor]:
    """Một hệ số cho mỗi ngày sự kiện của **một mã**, ngày cũ nhất trước.

    Tính từ sự kiện mới nhất về cũ nhất, vì quy giá điều chỉnh về giá gốc cần tích hệ số của
    các ngày muộn hơn. Ngày không có giá nào trước đó thì không điều chỉnh được phiên nào,
    nên bị bỏ.
    """
    by_day: dict[date, list[CorporateAction]] = {}
    for action in actions:
        by_day.setdefault(action.ex_date, []).append(action)

    later = 1.0
    result: list[DayFactor] = []
    for day in sorted(by_day, reverse=True):
        events = by_day[day]
        inferred = [a.factor for a in events if a.factor is not None]
        if inferred:
            price, volume = prod(inferred), 1.0
        else:
            previous = previous_close(day)
            if previous is None:
                continue
            price, volume = _combined(events, previous, later)
        later *= price
        result.append(DayFactor(day, price, volume))
    return result[::-1]


def _combined(
    events: Sequence[CorporateAction], previous: PreviousSession, later: float
) -> tuple[float, float]:
    """Công thức gộp cho các sự kiện nhập tay của một ngày."""
    dividend = sum(a.amount or 0.0 for a in events if a.type == "cash_dividend")
    ratio = sum(a.ratio or 0.0 for a in events)
    issued = sum((a.ratio or 0.0) * (a.price or 0.0) for a in events)
    close = previous.close
    if previous.adjusted:
        close = close * (1 + ratio) / later + dividend - issued
    remaining = close - dividend + issued
    if close <= 0 or remaining <= 0:
        raise SourceDataError(
            f"Sự kiện cho hệ số không dương: giá phiên trước {close:g}, cổ tức {dividend:g}",
            symbol=events[0].symbol,
            date=events[0].ex_date,
        )
    return remaining / (close * (1 + ratio)), 1 + ratio


def cumulative(factors: Sequence[DayFactor], days: Sequence[date]) -> tuple[np.ndarray, np.ndarray]:
    """Hệ số giá và khối lượng tích lũy tại mỗi ngày: tích của mọi ngày sự kiện **sau** nó.

    `factors` phải xếp theo ngày tăng dần và chỉ gồm sự kiện đến ngày đang xét.
    """
    events = np.array([f.ex_date for f in factors], dtype="datetime64[D]")
    position = np.searchsorted(events, np.asarray(days, dtype="datetime64[D]"), side="right")
    suffixes = []
    for values in ([f.price for f in factors], [f.volume for f in factors]):
        suffix = np.ones(len(values) + 1)
        suffix[:-1] = np.cumprod(values[::-1])[::-1]
        suffixes.append(suffix[position])
    return suffixes[0], suffixes[1]
