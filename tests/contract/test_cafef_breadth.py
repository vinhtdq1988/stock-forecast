"""Đếm mã tăng, giảm trên file toàn sàn nhỏ, so với số đếm tay (spec 004, FR-020)."""

import io
import zipfile
from collections.abc import Sequence
from datetime import date

import pytest

from stock_analysis.adapters.datasource.cafef_breadth import count_breadth
from stock_analysis.config.schema import CsvColumns, CsvFormat
from stock_analysis.core.errors import SourceDataError
from stock_analysis.core.extra_data import BreadthDay
from tests.helpers.cafef_zip import csv_name

DAY = date(2024, 1, 4)
FORMAT = CsvFormat(
    encoding="utf-8-sig",
    delimiter=",",
    decimal=".",
    date_format="%Y%m%d",
    price_multiplier=1000.0,
    columns=CsvColumns(
        symbol="<Ticker>",
        date="<DTYYYYMMDD>",
        open="<Open>",
        high="<High>",
        low="<Low>",
        close="<Close>",
        volume="<Volume>",
    ),
)
HEADER = "<Ticker>,<DTYYYYMMDD>,<Open>,<High>,<Low>,<Close>,<Volume>"
# Đóng cửa ba phiên 2, 3, 4/1/2024.
CLOSES = {
    "AAA": (10.0, 11.0, 10.5),  # tăng, giảm
    "BBB": (20.0, 21.0, 21.0),  # tăng, đứng
    "CCC": (30.0, 29.0, 28.0),  # giảm, giảm
    "VN3": (5.0, 5.0, 6.0),  # đứng, tăng
    "E1VFVN30": (15.0, 16.0, 17.0),  # quỹ
    "FUEVFVND": (15.0, 16.0, 17.0),  # quỹ
    "CMBB2301": (1.0, 2.0, 3.0),  # chứng quyền
}


def content(rows: Sequence[str]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr(csv_name("adjusted", DAY), "\r\n".join([HEADER, *rows]))
    return buffer.getvalue()


def market_rows() -> list[str]:
    # File của CafeF xếp ngày mới nhất trước.
    return [
        f"{symbol},2024010{day},{close},{close},{close},{close},100"
        for symbol, closes in CLOSES.items()
        for day, close in reversed(list(zip((2, 3, 4), closes, strict=True)))
    ]


def test_the_counts_match_the_hand_count() -> None:
    found = count_breadth(content(market_rows()), DAY, FORMAT, on_bad_row="error")

    assert found == (
        BreadthDay(date(2024, 1, 3), advancing=2, declining=1, unchanged=1),
        BreadthDay(date(2024, 1, 4), advancing=1, declining=2, unchanged=1),
    )


def test_funds_and_warrants_do_not_change_the_counts() -> None:
    stocks = [row for row in market_rows() if len(row.split(",")[0]) == 3]

    assert count_breadth(content(stocks), DAY, FORMAT, on_bad_row="error") == count_breadth(
        content(market_rows()), DAY, FORMAT, on_bad_row="error"
    )


def test_a_symbol_that_misses_a_session_is_compared_with_its_last_close() -> None:
    rows = [row for row in market_rows() if not row.startswith("AAA,20240103")]

    found = count_breadth(content(rows), DAY, FORMAT, on_bad_row="error")

    # AAA: 10 ngày 2/1 → 10,5 ngày 4/1 là tăng; ngày 3/1 không được đếm.
    assert found == (
        BreadthDay(date(2024, 1, 3), advancing=1, declining=1, unchanged=1),
        BreadthDay(date(2024, 1, 4), advancing=2, declining=1, unchanged=1),
    )


def test_a_bad_row_stops_the_count_unless_rows_may_be_skipped() -> None:
    rows = [*market_rows(), "DDD,20240104,x,x,x,x,1"]

    with pytest.raises(SourceDataError, match="DDD"):
        count_breadth(content(rows), DAY, FORMAT, on_bad_row="error")
    assert count_breadth(content(rows), DAY, FORMAT, on_bad_row="skip") == count_breadth(
        content(market_rows()), DAY, FORMAT, on_bad_row="error"
    )


def test_two_different_closes_of_one_day_are_refused() -> None:
    rows = [*market_rows(), "AAA,20240104,99,99,99,99,100"]

    with pytest.raises(SourceDataError, match="AAA"):
        count_breadth(content(rows), DAY, FORMAT, on_bad_row="error")
