"""Lịch giao dịch Việt Nam (F3.01).

Phiên giao dịch là ngày thứ Hai đến thứ Sáu không nằm trong danh sách nghỉ. Lịch chỉ trả lời
trong khoảng `valid_from`–`valid_through`; hỏi ngoài khoảng đó là lỗi, không đoán.
"""

from collections.abc import Iterable
from datetime import date, timedelta
from pathlib import Path
from typing import Self

import yaml

from stock_analysis.core.errors import CalendarRangeError, ConfigError

_FILE_KEYS = {"valid_from", "valid_through", "holidays", "unscheduled"}
_ONE_DAY = timedelta(days=1)


class TradingCalendar:
    """Trả lời ngày nào sàn giao dịch và đếm phiên."""

    def __init__(
        self,
        holidays: Iterable[date],
        *,
        valid_from: date,
        valid_through: date,
        unscheduled: Iterable[date] = (),
    ) -> None:
        if valid_from > valid_through:
            raise ConfigError(f"Lịch nghỉ: valid_from {valid_from} sau {valid_through}")
        self.valid_from = valid_from
        self.valid_through = valid_through
        self._unscheduled = frozenset(unscheduled)
        self._closed = frozenset(holidays) | self._unscheduled

    @classmethod
    def from_yaml(cls, path: Path) -> Self:
        """Đọc file `holidays_vn.yaml`."""
        try:
            data = yaml.safe_load(path.read_text(encoding="utf-8-sig"))
        except (OSError, yaml.YAMLError) as error:
            raise ConfigError(f"Không đọc được file lịch nghỉ {path}: {error}") from error
        if not isinstance(data, dict) or not _FILE_KEYS - {"unscheduled"} <= set(data):
            raise ConfigError(f"File lịch nghỉ {path} cần valid_from, valid_through và holidays")
        unknown = sorted(str(key) for key in set(data) - _FILE_KEYS)
        if unknown:
            raise ConfigError(f"File lịch nghỉ {path} có khóa lạ: {', '.join(unknown)}")

        holidays = data["holidays"] or []
        unscheduled = data.get("unscheduled") or []
        values = [data["valid_from"], data["valid_through"], *holidays, *unscheduled]
        wrong = [value for value in values if type(value) is not date]
        if wrong:
            raise ConfigError(f"File lịch nghỉ {path} có giá trị không phải ngày: {wrong[0]!r}")
        return cls(
            holidays,
            valid_from=data["valid_from"],
            valid_through=data["valid_through"],
            unscheduled=unscheduled,
        )

    def is_trading_day(self, day: date) -> bool:
        self._require_covered(day)
        return day.weekday() < 5 and day not in self._closed

    def is_unscheduled(self, day: date) -> bool:
        """Sàn nghỉ ngoài kế hoạch, ví dụ sự cố hệ thống."""
        self._require_covered(day)
        return day in self._unscheduled

    def trading_days(self, start: date, end: date) -> list[date]:
        """Các phiên từ `start` đến `end`, gồm cả hai đầu."""
        days = (start + timedelta(offset) for offset in range((end - start).days + 1))
        return [day for day in days if self.is_trading_day(day)]

    def next_trading_day(self, day: date) -> date:
        """Phiên đầu tiên sau `day`."""
        return self._step(day, _ONE_DAY)

    def previous_trading_day(self, day: date) -> date:
        """Phiên gần nhất trước `day`."""
        return self._step(day, -_ONE_DAY)

    def add_sessions(self, day: date, count: int) -> date:
        """Đi `count` phiên từ `day` (âm là lùi). `count` = 0 đòi hỏi `day` là một phiên."""
        if count == 0 and not self.is_trading_day(day):
            raise ValueError(f"{day} không phải phiên giao dịch")
        for _ in range(abs(count)):
            day = self.next_trading_day(day) if count > 0 else self.previous_trading_day(day)
        return day

    def _step(self, day: date, delta: timedelta) -> date:
        day += delta
        while not self.is_trading_day(day):
            day += delta
        return day

    def _require_covered(self, day: date) -> None:
        if not self.valid_from <= day <= self.valid_through:
            raise CalendarRangeError(
                f"Lịch nghỉ chỉ phủ {self.valid_from} đến {self.valid_through}, cần ngày {day}. "
                "Hãy bổ sung config/holidays_vn.yaml."
            )
