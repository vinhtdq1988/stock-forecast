"""Đọc file CSV của CafeF trong zip, theo định dạng khai báo ở `csv_cafef.format`.

Dòng hỏng được báo kèm số dòng, không bao giờ bỏ qua im lặng. `on_bad_row="error"` loại cả
mã có dòng hỏng; `"skip"` chỉ bỏ dòng đó. File không dùng được (không phải zip, sai tiêu đề)
là `SourceDataError`, không trả dòng nào.
"""

import csv
import io
import re
import zipfile
import zlib
from collections.abc import Collection, Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date, datetime

import pandas as pd

from stock_analysis.adapters.datasource.cafef_names import csv_name
from stock_analysis.config.schema import CsvFormat
from stock_analysis.core.errors import SourceDataError
from stock_analysis.core.models import Dataset, RowError

_NUMBER = re.compile(r"-?\d+(\.\d+)?([eE][-+]?\d+)?")
_INTEGER = re.compile(r"\d+")
_PRICES = ("open", "high", "low", "close")
_COLUMNS = ("symbol", "date", *_PRICES, "volume")

Row = tuple[str, date, float, float, float, float, int]


@dataclass(frozen=True)
class ParsedFile:
    """Kết quả đọc một file CafeF: bảng giá, lỗi từng dòng, lỗi từng mã và cảnh báo."""

    bars: pd.DataFrame
    row_errors: tuple[RowError, ...]
    symbol_errors: dict[str, str]
    warnings: tuple[str, ...]


@contextmanager
def _rows(
    content: bytes, dataset: Dataset, day: date, fmt: CsvFormat
) -> Iterator[tuple[dict[str, int], Iterator[tuple[int, list[str]]]]]:
    """Mở zip, kiểm tra tiêu đề, trả vị trí từng cột và các dòng kèm số dòng."""
    member = csv_name(dataset, day)
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            if member not in archive.namelist():
                raise SourceDataError(f"Trong zip không có file {member}")
            with archive.open(member) as handle:
                text = io.TextIOWrapper(handle, encoding=fmt.encoding, newline="")
                reader = csv.reader(text, delimiter=fmt.delimiter)
                header = next(reader, [])
                names = fmt.columns.model_dump()
                missing = [name for name in names.values() if name not in header]
                if missing:
                    raise SourceDataError(f"File {member} thiếu cột: {', '.join(missing)}")
                positions = {field: header.index(name) for field, name in names.items()}
                yield positions, ((reader.line_num, row) for row in reader)
    except (zipfile.BadZipFile, zlib.error, EOFError) as error:
        raise SourceDataError(f"File zip hỏng hoặc bị cắt cụt ({member}): {error}") from error
    except UnicodeDecodeError as error:
        raise SourceDataError(f"File {member} không phải {fmt.encoding}: {error}") from error


def _number(text: str, decimal: str) -> float:
    if decimal != ".":
        if "." in text:
            raise ValueError(f"số có dấu phân cách hàng nghìn: {text!r}")
        text = text.replace(decimal, ".")
    if not _NUMBER.fullmatch(text):
        raise ValueError(f"không phải số: {text!r}")
    return float(text)


def _parse(row: list[str], positions: dict[str, int], fmt: CsvFormat, multiplier: float) -> Row:
    if len(row) <= max(positions.values()):
        raise ValueError("thiếu trường")
    day = datetime.strptime(row[positions["date"]], fmt.date_format).date()  # noqa: DTZ007 - chỉ lấy ngày
    open_, high, low, close = (
        round(_number(row[positions[name]], fmt.decimal) * multiplier, 6) for name in _PRICES
    )
    volume = row[positions["volume"]]
    if not _INTEGER.fullmatch(volume):
        raise ValueError(f"khối lượng không phải số nguyên: {volume!r}")
    return row[positions["symbol"]], day, open_, high, low, close, int(volume)


def _as_line(row: list[str], delimiter: str) -> str:
    """Ghép lại dòng để báo lỗi, giữ dấu nháy quanh trường chứa dấu phân cách."""
    buffer = io.StringIO()
    csv.writer(buffer, delimiter=delimiter, lineterminator="").writerow(row)
    return buffer.getvalue()


def check_file(
    content: bytes,
    dataset: Dataset,
    day: date,
    fmt: CsvFormat,
    *,
    required: Collection[str] = (),
) -> None:
    """Chỉ chấp nhận file mở được, đúng tiêu đề và có dòng ngày `D`.

    `required` là các mã bắt buộc phải có dòng ngày `D` (ví dụ VNINDEX của file chỉ số).
    """
    wanted_date = day.strftime(fmt.date_format)
    missing = set(required)
    found = False
    with _rows(content, dataset, day, fmt) as (positions, rows):
        for _, row in rows:
            if len(row) <= positions["date"] or row[positions["date"]] != wanted_date:
                continue
            found = True
            missing.discard(row[positions["symbol"]])
            if not missing:
                return
    if not found:
        raise SourceDataError(f"File {csv_name(dataset, day)} không có dòng ngày {day}")
    raise SourceDataError(
        f"File {csv_name(dataset, day)} không có {', '.join(sorted(missing))} ngày {day}"
    )


def _table(rows: list[Row]) -> pd.DataFrame:
    frame = pd.DataFrame(rows, columns=list(_COLUMNS))
    frame["date"] = pd.to_datetime(frame["date"])
    for name in _PRICES:
        frame[name] = frame[name].astype("float64")
    frame["volume"] = frame["volume"].astype("int64")
    return frame


def read_file(
    content: bytes,
    dataset: Dataset,
    day: date,
    symbols: Sequence[str],
    fmt: CsvFormat,
    *,
    on_bad_row: str,
    price_multiplier: float | None = None,
) -> ParsedFile:
    """Đọc các dòng của `symbols`. Giá được nhân với `price_multiplier` (mặc định theo `fmt`)."""
    wanted = set(symbols)
    multiplier = fmt.price_multiplier if price_multiplier is None else price_multiplier
    kept: dict[tuple[str, date], tuple[int, str, Row]] = {}
    errors: list[RowError] = []
    conflicts: dict[tuple[str, date], list[tuple[int, str]]] = {}
    repeated: list[tuple[str, date]] = []

    with _rows(content, dataset, day, fmt) as (positions, rows):
        column = positions["symbol"]
        for line, row in rows:
            if len(row) <= column or row[column] not in wanted:
                continue
            text = _as_line(row, fmt.delimiter)
            try:
                parsed = _parse(row, positions, fmt, multiplier)
            except ValueError as error:
                errors.append(
                    RowError(
                        dataset=dataset,
                        line=line,
                        symbol=row[column],
                        value=text,
                        reason=str(error),
                    )
                )
                continue
            key = (parsed[0], parsed[1])
            if key in conflicts:
                conflicts[key].append((line, text))
            elif key not in kept:
                kept[key] = (line, text, parsed)
            elif kept[key][2] == parsed:
                repeated.append(key)
            else:
                first_line, first_text, _ = kept.pop(key)
                conflicts[key] = [(first_line, first_text), (line, text)]

    # Không tự chọn một trong các dòng khác nhau của cùng một mã, ngày.
    for (symbol, when), found in conflicts.items():
        lines = ", ".join(str(line) for line, _ in found)
        errors += [
            RowError(
                dataset=dataset,
                line=line,
                symbol=symbol,
                value=text,
                reason=f"khác giá trị giữa các dòng {lines} của ngày {when}",
            )
            for line, text in found
        ]
    errors.sort(key=lambda e: e.line)

    symbol_errors: dict[str, str] = {}
    if on_bad_row == "error":
        for error_row in errors:
            if error_row.symbol is not None and error_row.symbol not in symbol_errors:
                symbol_errors[error_row.symbol] = (
                    f"File {dataset} có dòng hỏng, dòng {error_row.line}: {error_row.reason}"
                )
    warnings = tuple(
        f"{symbol}: dòng trùng ngày {when} trong file {dataset}, giữ một dòng"
        for symbol, when in sorted(set(repeated))
    )
    good = [row for _, _, row in kept.values() if row[0] not in symbol_errors]
    good.sort(key=lambda row: kept[row[0], row[1]][0])
    return ParsedFile(_table(good), tuple(errors), symbol_errors, warnings)
