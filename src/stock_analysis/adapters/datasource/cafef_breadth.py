"""Độ rộng thị trường: đếm mã tăng, giảm từ file giá điều chỉnh toàn sàn của CafeF (spec 004).

Dùng giá điều chỉnh để ngày chia quyền không bị đếm nhầm là giảm giá. Số đếm lấy từ mọi cổ phiếu
trong file, không phụ thuộc danh sách mã đang theo dõi.
"""

import re
from datetime import date

from stock_analysis.adapters.datasource.cafef_reader import _parse, _rows
from stock_analysis.config.schema import CsvFormat
from stock_analysis.core.errors import SourceDataError
from stock_analysis.core.extra_data import BreadthDay

# Mã cổ phiếu ở HOSE có đúng ba ký tự. Quỹ (E1VFVN30, FUEVFVND) và chứng quyền (CMBB2301) dài hơn.
_STOCK = re.compile(r"[A-Z][A-Z0-9]{2}")


def count_breadth(
    content: bytes, day: date, fmt: CsvFormat, *, on_bad_row: str
) -> tuple[BreadthDay, ...]:
    """Số mã tăng, giảm, đứng giá của từng phiên trong file có ngày `day`, cũ nhất trước.

    Mỗi mã được so với giá đóng cửa gần nhất trước đó của chính nó; phiên đầu tiên của một mã không
    được đếm. `on_bad_row="error"` thì dòng hỏng là `SourceDataError`, `"skip"` thì bỏ dòng đó.
    """
    closes: dict[str, dict[date, float]] = {}
    with _rows(content, "adjusted", day, fmt) as (positions, rows):
        column = positions["symbol"]
        for line, row in rows:
            if len(row) <= column or not _STOCK.fullmatch(row[column]):
                continue
            try:
                symbol, when, *_, close, _ = _parse(row, positions, fmt, fmt.price_multiplier)
                if closes.setdefault(symbol, {}).setdefault(when, close) != close:
                    raise ValueError(f"hai giá đóng cửa khác nhau trong ngày {when}")
            except ValueError as error:
                if on_bad_row == "skip":
                    continue
                raise SourceDataError(
                    f"File giá điều chỉnh có dòng hỏng, dòng {line} ({row[column]}): {error}"
                ) from error

    counts: dict[date, list[int]] = {}
    for found in closes.values():
        known = sorted(found)
        for previous, current in zip(known, known[1:], strict=False):
            change = found[current] - found[previous]
            position = 0 if change > 0 else 1 if change < 0 else 2
            counts.setdefault(current, [0, 0, 0])[position] += 1
    return tuple(BreadthDay(when, *counts[when]) for when in sorted(counts))
