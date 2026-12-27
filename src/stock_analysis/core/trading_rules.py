"""Quy tắc giao dịch theo ngày hiệu lực: lô, biên độ, bước giá, thuế bán và ngày cổ phiếu về.

Chỉ gồm kiểu dữ liệu và hàm thuần. Phần đọc `config/trading_rules_vn.yaml` nằm ở
`config/trading_rules.py`.
"""

import math
from collections.abc import Collection
from dataclasses import dataclass
from datetime import date
from typing import Any, Literal, get_args

from stock_analysis.core.errors import ConfigError

RuleName = Literal["lot_size", "price_band", "tick_size", "sell_tax", "settlement"]
RULE_NAMES: tuple[RuleName, ...] = get_args(RuleName)
# Bước giá: các cặp (giá từ, bước), giá thấp nhất trước.
Ticks = tuple[tuple[float, float], ...]
# Bù sai số số thực khi chia cho bước giá.
_EPSILON = 1e-9


@dataclass(frozen=True)
class RulePeriod:
    """Giá trị của một quy tắc trên một sàn, từ `start` đến hết `end` (trống là chưa hết hạn)."""

    rule: RuleName
    exchange: str
    start: date
    end: date | None
    value: Any
    source: str
    verified: bool

    def covers(self, day: date) -> bool:
        return self.start <= day and (self.end is None or day <= self.end)


@dataclass(frozen=True)
class DayRules:
    """Mọi quy tắc có hiệu lực trong một ngày.

    `settlement` là số phiên từ phiên mua đến phiên đầu tiên bán được ở giá mở cửa.
    """

    lot_size: int
    price_band: float
    ticks: Ticks
    sell_tax: float
    settlement: int


@dataclass(frozen=True)
class TradingRules:
    """Bảng quy tắc đã kiểm: mỗi quy tắc của mỗi sàn không chồng ngày và không hở ngày."""

    periods: tuple[RulePeriod, ...]

    def _value(self, rule: RuleName, day: date, exchange: str) -> Any:
        for period in self.periods:
            if period.rule == rule and period.exchange == exchange and period.covers(day):
                return period.value
        raise ConfigError(f"Bảng quy tắc thị trường không có {rule} của sàn {exchange} ngày {day}")

    def on(self, day: date, exchange: str) -> DayRules:
        """Quy tắc của `exchange` trong ngày `day`; ngoài bảng thì báo `ConfigError`."""
        return DayRules(
            lot_size=self._value("lot_size", day, exchange),
            price_band=self._value("price_band", day, exchange),
            ticks=self._value("tick_size", day, exchange),
            sell_tax=self._value("sell_tax", day, exchange),
            settlement=self._value("settlement", day, exchange),
        )

    def unverified(self, start: date, end: date, exchanges: Collection[str]) -> list[RulePeriod]:
        """Các dòng có hiệu lực trong giai đoạn mà chưa được đối chiếu với văn bản gốc."""
        return [
            item
            for item in self.periods
            if not item.verified
            and item.exchange in exchanges
            and item.start <= end
            and (item.end is None or item.end >= start)
        ]


def tick_size(price: float, ticks: Ticks) -> float:
    """Bước giá áp dụng cho mức `price`."""
    return next(step for start, step in reversed(ticks) if price >= start)


def price_limits(reference: float, rules: DayRules) -> tuple[float, float]:
    """(giá sàn, giá trần) từ giá tham chiếu, làm tròn vào trong biên độ theo bước giá."""
    low = reference * (1 - rules.price_band)
    high = reference * (1 + rules.price_band)
    low_step, high_step = tick_size(low, rules.ticks), tick_size(high, rules.ticks)
    return (
        math.ceil(low / low_step - _EPSILON) * low_step,
        math.floor(high / high_step + _EPSILON) * high_step,
    )
