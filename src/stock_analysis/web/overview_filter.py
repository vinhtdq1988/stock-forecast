"""Lọc và ghim mã ở trang tổng quan (FR-805). Không biết FastAPI và không ghi gì vào kho.

Mã ghim là sở thích hiển thị của một trình duyệt nên nằm trong cookie. Cookie do người xem gửi lên,
vì vậy chỉ những mã có trong cấu hình mới được giữ lại.
"""

import unicodedata
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import Literal

from stock_analysis.web.views import OverviewView

# `uncertain` là dự báo bất định; `none` là chưa có dự báo; chuỗi rỗng là không lọc.
Trend = Literal["", "UP", "SIDEWAYS", "DOWN", "uncertain", "none"]

# Dấu ngăn được phép đứng trong cookie mà không cần bọc nháy, và không có trong mã nào.
_SEPARATOR = "."


@dataclass(frozen=True)
class OverviewFilter:
    """Điều kiện lọc đang chọn; giá trị mặc định là hiện mọi mã."""

    text: str = ""
    trend: Trend = ""
    pinned_only: bool = False

    @property
    def active(self) -> bool:
        return bool(self.text or self.trend or self.pinned_only)

    def params(self) -> dict[str, str]:
        """Tham số địa chỉ của các điều kiện đang dùng, để đường dẫn giữ nguyên bộ lọc."""
        chosen = {"q": self.text, "trend": self.trend, "pinned": "1" if self.pinned_only else ""}
        return {name: value for name, value in chosen.items() if value}


def read_favorites(cookie: str | None, symbols: Sequence[str]) -> frozenset[str]:
    """Các mã đã ghim trong cookie; mã lạ bị bỏ qua."""
    return frozenset((cookie or "").split(_SEPARATOR)) & frozenset(symbols)


def write_favorites(favorites: Iterable[str]) -> str:
    return _SEPARATOR.join(sorted(favorites))


def _fold(text: str) -> str:
    """Chữ thường không dấu, để gõ “ngan hang” vẫn tìm thấy “Ngân hàng”."""
    plain = unicodedata.normalize("NFD", text.casefold().replace("đ", "d"))
    return "".join(char for char in plain if not unicodedata.combining(char))


def visible_symbols(
    view: OverviewView, chosen: OverviewFilter, favorites: frozenset[str]
) -> tuple[str, ...]:
    """Các mã khớp mọi điều kiện, mã ghim đứng trước, còn lại giữ thứ tự cấu hình.

    Trạng thái dự báo khớp khi **ít nhất một khung** của mã ở trạng thái đó.
    """
    states: dict[str, set[str]] = {symbol: set() for symbol in view.symbols}
    forecasted = {(cell.symbol, cell.horizon) for cell in view.cells}
    for cell in view.cells:
        found = states.setdefault(cell.symbol, set())
        found.add(cell.label)
        if cell.uncertain:
            found.add("uncertain")
    wanted = _fold(chosen.text.strip())

    def matches(symbol: str) -> bool:
        if chosen.pinned_only and symbol not in favorites:
            return False
        if wanted not in _fold(symbol) and wanted not in _fold(view.names.get(symbol, "")):
            return False
        if chosen.trend == "none":
            return any((symbol, horizon) not in forecasted for horizon in view.horizons)
        return not chosen.trend or chosen.trend in states[symbol]

    kept = [symbol for symbol in view.symbols if matches(symbol)]
    return tuple(sorted(kept, key=lambda symbol: symbol not in favorites))
