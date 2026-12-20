"""Đọc file CafeF: đơn vị, cột, dòng hỏng, dòng trùng, file không dùng được."""

import io
import zipfile
from datetime import date
from typing import Any

import pandas as pd
import pytest

from stock_analysis.adapters.datasource.cafef_reader import check_file, read_file
from stock_analysis.config.schema import CsvFormat
from stock_analysis.core.errors import SourceDataError

DAY = date(2024, 6, 28)
HEADER = "<Ticker>,<DTYYYYMMDD>,<Open>,<High>,<Low>,<Close>,<Volume>"
MEMBER = "CafeF.RAW_HSX.Upto28.06.2024.csv"


def csv_format(**changes: Any) -> CsvFormat:
    values: dict[str, Any] = {
        "encoding": "utf-8-sig",
        "delimiter": ",",
        "decimal": ".",
        "date_format": "%Y%m%d",
        "price_multiplier": 1000,
        "columns": {
            "symbol": "<Ticker>",
            "date": "<DTYYYYMMDD>",
            "open": "<Open>",
            "high": "<High>",
            "low": "<Low>",
            "close": "<Close>",
            "volume": "<Volume>",
        },
    }
    return CsvFormat.model_validate({**values, **changes})


def archive(*rows: str, header: str = HEADER, member: str = MEMBER) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as zipped:
        zipped.writestr(
            member, "".join(f"{line}\r\n" for line in (header, *rows)).encode("utf-8-sig")
        )
        zipped.writestr(
            "CafeF.RAW_HNX.Upto28.06.2024.csv", f"{HEADER}\r\nVCB,20240628,1,1,1,1,1\r\n"
        )
    return buffer.getvalue()


def read(content: bytes, *symbols: str, on_bad_row: str = "error", **changes: Any) -> Any:
    return read_file(
        content,
        "raw",
        DAY,
        symbols or ("VCB", "MBB"),
        csv_format(**changes),
        on_bad_row=on_bad_row,
    )


GOOD = "MBB,20240628,22.5,22.9,22.4,22.8,1500000"


def test_prices_are_converted_to_dong_and_only_wanted_symbols_are_kept() -> None:
    result = read(
        archive("AAA,20240628,1,1,1,1,1", "VCB,20240628,6.25,6.26,6.18,6.19,483500", GOOD)
    )

    assert result.bars.to_dict("records") == [
        {
            "symbol": "VCB",
            "date": pd.Timestamp("2024-06-28"),
            "open": 6250.0,
            "high": 6260.0,
            "low": 6180.0,
            "close": 6190.0,
            "volume": 483500,
        },
        {
            "symbol": "MBB",
            "date": pd.Timestamp("2024-06-28"),
            "open": 22500.0,
            "high": 22900.0,
            "low": 22400.0,
            "close": 22800.0,
            "volume": 1500000,
        },
    ]
    assert result.bars["volume"].dtype == "int64"
    assert (result.row_errors, result.symbol_errors, result.warnings) == ((), {}, ())


def test_index_values_stay_in_points() -> None:
    content = archive(
        "VNINDEX,20240628,1,2,1,1245.32,9",
        member="CafeF.INDEX.Upto28.06.2024.csv",
    )

    result = read_file(
        content, "index", DAY, ("VNINDEX",), csv_format(), on_bad_row="error", price_multiplier=1
    )

    assert result.bars["close"].tolist() == [1245.32]


def test_missing_column_is_named_and_nothing_is_returned() -> None:
    header = "<Ticker>,<DTYYYYMMDD>,<Open>,<High>,<Low>,<Close>"

    with pytest.raises(SourceDataError, match="<Volume>"):
        read(archive("VCB,20240628,1,1,1,1", header=header))


@pytest.mark.parametrize(
    "bad",
    [
        "VCB,20240627,1,1,1,abc,1",
        "VCB,20240627,1,1,1,,1",
        "VCB,20240627,1,1,1,nan,1",
        'VCB,20240627,1,1,1,"1,000.5",1',
        "VCB,20240627,1,1,1,1,1.5",
        "VCB,2024-06-27,1,1,1,1,1",
        "VCB,20240627,1,1,1",
        "VCB",
    ],
)
def test_bad_row_names_its_line_and_drops_the_symbol(bad: str) -> None:
    result = read(archive(GOOD, "VCB,20240628,1,1,1,1,1", bad))

    assert [(e.line, e.symbol, e.dataset) for e in result.row_errors] == [(4, "VCB", "raw")]
    assert result.row_errors[0].value == bad
    assert set(result.symbol_errors) == {"VCB"}
    assert "dòng 4" in result.symbol_errors["VCB"]
    assert set(result.bars["symbol"]) == {"MBB"}


def test_skip_keeps_the_good_rows_of_the_symbol() -> None:
    result = read(archive("VCB,20240628,1,1,1,1,1", "VCB,20240627,1,1,1,x,1"), on_bad_row="skip")

    assert result.symbol_errors == {}
    assert [e.line for e in result.row_errors] == [3]
    assert result.bars["date"].tolist() == [pd.Timestamp("2024-06-28")]


def test_identical_duplicate_rows_are_kept_once_with_a_warning() -> None:
    result = read(archive(GOOD, GOOD))

    assert len(result.bars) == 1
    assert result.row_errors == ()
    assert "MBB" in result.warnings[0]
    assert "2024-06-28" in result.warnings[0]


@pytest.mark.parametrize("on_bad_row", ["error", "skip"])
def test_conflicting_duplicate_rows_are_bad_rows(on_bad_row: str) -> None:
    other = GOOD.replace("22.8", "22.7")
    result = read(archive(GOOD, "MBB,20240627,1,1,1,1,1", other), on_bad_row=on_bad_row)

    assert [e.line for e in result.row_errors] == [2, 4]
    assert "2, 4" in result.row_errors[0].reason
    if on_bad_row == "skip":
        assert result.bars["date"].tolist() == [pd.Timestamp("2024-06-27")]
    else:
        assert result.bars.empty
        assert set(result.symbol_errors) == {"MBB"}


def test_no_wanted_rows_gives_an_empty_typed_table() -> None:
    result = read(archive("AAA,20240628,1,1,1,1,1"))

    assert result.bars.empty
    assert result.bars["date"].dtype.kind == "M"
    assert result.bars["volume"].dtype == "int64"


def test_renamed_columns_and_other_units_are_read_from_configuration() -> None:
    header = "Ma;Ngay;Mo;Cao;Thap;Dong;KL"
    columns = dict(zip(csv_format().columns.model_dump(), header.split(";"), strict=True))

    result = read(
        archive("VCB;28/06/2024;6250,5;6300;6200;6250;100", header=header),
        columns=columns,
        delimiter=";",
        decimal=",",
        date_format="%d/%m/%Y",
        price_multiplier=1,
    )

    assert result.bars[["open", "close"]].values.tolist() == [[6250.5, 6250.0]]


def test_valid_file_passes_the_check() -> None:
    check_file(archive(GOOD), "raw", DAY, csv_format())


@pytest.mark.parametrize(
    ("content", "message"),
    [
        (archive(GOOD)[:40], "zip"),
        (b"<html>not found</html>", "zip"),
        (archive(GOOD, member="khac.csv"), MEMBER),
        (archive(GOOD, header="a,b,c"), "<Ticker>"),
        (archive("MBB,20240627,1,1,1,1,1"), "2024-06-28"),
        (archive(), "2024-06-28"),
    ],
)
def test_unusable_file_is_refused(content: bytes, message: str) -> None:
    with pytest.raises(SourceDataError, match=message):
        check_file(content, "raw", DAY, csv_format())


def test_check_can_require_rows_of_given_codes_on_the_day() -> None:
    content = archive(
        "HNX-INDEX,20240628,1,1,1,1,1",
        "VNINDEX,20240627,1,1,1,1,1",
        member="CafeF.INDEX.Upto28.06.2024.csv",
    )

    with pytest.raises(SourceDataError, match="VNINDEX"):
        check_file(content, "index", DAY, csv_format(), required=("VNINDEX",))
