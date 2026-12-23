"""File JSON gộp cho một lần gọi API: một mã, một khoảng ngày (FR-020).

Phản hồi của nguồn API được quy về một khuôn chung rồi lưu vào kho thô như một file. Nội dung
xác định, không chứa thời điểm tải: cùng dữ liệu thì cùng mã băm, kho thô không lưu trùng.
Thời điểm tải nằm ở `RawFile.fetched_at` và thành cột `ingested_at` khi đọc ngược.

```json
{"format": "stock-analysis-api-bars@1", "symbol": "VNM", "from": "2024-06-03", "to": "2024-06-04",
 "unit": {"price": "dong", "volume": "shares"},
 "bars": [{"date": "2024-06-03", "open": 70000.0, "high": 71000.0, "low": 69500.0,
           "close": 70500.0, "volume": 1200000}]}
```

Adapter của từng nguồn tự đổi đơn vị của nguồn sang đồng và cổ phiếu trước khi ghi.
"""

import json
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from typing import Any

import pandas as pd

from stock_analysis.core.errors import SourceDataError
from stock_analysis.core.models import BarBatch, RawFile

ENVELOPE_FORMAT = "stock-analysis-api-bars@1"
_UNIT = {"price": "dong", "volume": "shares"}
_PRICES = ("open", "high", "low", "close")
_TIMESTAMP = "datetime64[us, UTC]"


@dataclass(frozen=True)
class ApiBar:
    """Một phiên giá, đã quy về đồng và cổ phiếu."""

    day: date
    open: float
    high: float
    low: float
    close: float
    volume: int


def write_envelope(symbol: str, start: date, end: date, bars: Sequence[ApiBar]) -> bytes:
    """Nội dung file, xếp theo ngày, cùng dữ liệu thì cùng từng byte."""
    document = {
        "format": ENVELOPE_FORMAT,
        "symbol": symbol,
        "from": start.isoformat(),
        "to": end.isoformat(),
        "unit": _UNIT,
        "bars": [
            {
                "date": bar.day.isoformat(),
                "open": bar.open,
                "high": bar.high,
                "low": bar.low,
                "close": bar.close,
                "volume": bar.volume,
            }
            for bar in sorted(bars, key=lambda b: b.day)
        ],
    }
    return (json.dumps(document, sort_keys=True, ensure_ascii=False, indent=1) + "\n").encode()


def _number(row: dict[str, Any], name: str, *, integer: bool = False) -> float:
    value = row.get(name)
    if isinstance(value, int | float) and not isinstance(value, bool):
        if integer and not isinstance(value, int):
            raise SourceDataError(f"File gộp: cột {name} phải là số nguyên, nhận {value!r}")
        return float(value)
    raise SourceDataError(f"File gộp: dòng giá thiếu hoặc sai kiểu cột {name}: {value!r}")


def _day(document: dict[str, Any], key: str) -> date:
    try:
        return date.fromisoformat(str(document[key]))
    except (KeyError, ValueError) as error:
        raise SourceDataError(
            f"File gộp: {key} phải là ngày dạng YYYY-MM-DD, nhận {document.get(key)!r}"
        ) from error


def _load(content: bytes) -> dict[str, Any]:
    try:
        document = json.loads(content)
    except ValueError as error:
        raise SourceDataError("File gộp có định dạng lạ: không phải JSON") from error
    if not isinstance(document, dict) or document.get("format") != ENVELOPE_FORMAT:
        found = document.get("format") if isinstance(document, dict) else type(document).__name__
        raise SourceDataError(f"File gộp có định dạng lạ: cần {ENVELOPE_FORMAT!r}, nhận {found!r}")
    return document


def read_envelope(content: bytes, file: RawFile) -> BarBatch:
    """Đọc ngược file gộp thành `BarBatch`; sai khuôn thì báo `SourceDataError`, không tạo gì."""
    document = _load(content)
    if document.get("unit") != _UNIT:
        raise SourceDataError(f"File gộp: đơn vị phải là {_UNIT}, nhận {document.get('unit')!r}")
    symbol = document.get("symbol")
    if not isinstance(symbol, str) or not symbol:
        raise SourceDataError(f"File gộp: symbol phải là mã không rỗng, nhận {symbol!r}")
    start, end = _day(document, "from"), _day(document, "to")
    rows = document.get("bars")
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        raise SourceDataError("File gộp: bars phải là danh sách các dòng giá")

    records = []
    for row in rows:
        day = _day(row, "date")
        if not start <= day <= end:
            raise SourceDataError(f"File gộp: ngày {day} ngoài khoảng {start} đến {end}")
        records.append(
            {
                "symbol": symbol,
                "date": pd.Timestamp(day),
                **{name: float(_number(row, name)) for name in _PRICES},
                "volume": int(_number(row, "volume", integer=True)),
            }
        )
    days = [record["date"] for record in records]
    if len(set(days)) != len(days):
        raise SourceDataError(f"File gộp: có ngày trùng trong bars của {symbol}")

    frame = pd.DataFrame(
        records,
        columns=["symbol", "date", *_PRICES, "volume"],
    ).astype({"date": "datetime64[us]", "volume": "int64", **dict.fromkeys(_PRICES, "float64")})
    ingested = pd.Series(file.fetched_at, index=frame.index, dtype=_TIMESTAMP)
    bars = frame.assign(
        derived=False, source=file.source, ingested_at=ingested, file_id=file.file_id
    )
    return BarBatch(bars=bars.sort_values("date", ignore_index=True))
