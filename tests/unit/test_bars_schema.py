"""Bảng giá chuẩn (F0.07 (a)): đủ cột, đúng kiểu; giá trị nguồn được giữ nguyên."""

from datetime import datetime

import pandas as pd
import pytest

from stock_analysis.core.bars import BAR_COLUMNS, validate_bars
from stock_analysis.core.errors import SourceDataError
from tests.helpers.clock import VIETNAM


def table(**changes: object) -> pd.DataFrame:
    frame = pd.DataFrame(
        {
            "symbol": ["VCB", "VCB"],
            "date": pd.to_datetime(["2024-06-27", "2024-06-28"]),
            "open": [90_000.0, 91_000.0],
            "high": [92_000.0, 93_000.0],
            "low": [89_000.0, 90_000.0],
            "close": [91_000.0, 92_000.0],
            "volume": [1_000_000, 0],
            "derived": [False, False],
            "source": ["csv_cafef", "csv_cafef"],
            "ingested_at": [datetime(2024, 6, 28, 22, tzinfo=VIETNAM)] * 2,
        }
    )
    for column, values in changes.items():
        frame[column] = values
    return frame


def test_valid_table_is_returned_unchanged() -> None:
    frame = table()

    assert validate_bars(frame) is frame
    assert list(frame.columns) == list(BAR_COLUMNS)


def test_optional_and_extra_columns_are_allowed() -> None:
    validate_bars(table(value=[1.0, None], file_id=["a", "b"]))


def test_empty_table_with_the_right_types_is_valid() -> None:
    validate_bars(table().iloc[0:0])


@pytest.mark.parametrize("column", BAR_COLUMNS)
def test_missing_column_is_named(column: str) -> None:
    with pytest.raises(SourceDataError, match=column):
        validate_bars(table().drop(columns=column))


@pytest.mark.parametrize(
    ("column", "values"),
    [
        ("open", ["a", "b"]),
        ("close", [91_000.0, None]),
        ("volume", [1.5, 2.0]),
        ("date", ["2024-06-27", "2024-06-28"]),
        ("date", pd.to_datetime(["2024-06-27 09:00", "2024-06-28 00:00"])),
        ("date", [pd.NaT, pd.Timestamp("2024-06-28")]),
        ("derived", [0, 1]),
        ("source", ["csv_cafef", None]),
        ("ingested_at", pd.to_datetime(["2024-06-28 22:00", "2024-06-28 22:00"])),
        ("value", ["x", "y"]),
    ],
)
def test_wrong_type_is_rejected(column: str, values: object) -> None:
    with pytest.raises(SourceDataError, match=column):
        validate_bars(table(**{column: values}))


@pytest.mark.parametrize("symbol", ["vcb", "", " VCB", "VC B", None])
def test_bad_symbol_is_rejected(symbol: str | None) -> None:
    with pytest.raises(SourceDataError, match="symbol"):
        validate_bars(table(symbol=["VCB", symbol]))


def test_invalid_prices_are_kept_as_the_source_gave_them() -> None:
    frame = table(high=[80_000.0, 93_000.0], low=[95_000.0, -1.0])

    assert validate_bars(frame)[["high", "low"]].values.tolist() == [
        [80_000.0, 95_000.0],
        [93_000.0, -1.0],
    ]
