"""`api_envelope`: file JSON gộp của một lần gọi API, ghi xác định và đọc ngược thành `BarBatch`."""

import json
from datetime import UTC, date, datetime
from typing import Any

import pandas as pd
import pytest

from stock_analysis.adapters.datasource.api_envelope import (
    ENVELOPE_FORMAT,
    ApiBar,
    read_envelope,
    write_envelope,
)
from stock_analysis.core.bars import validate_bars
from stock_analysis.core.errors import SourceDataError
from stock_analysis.core.models import RawFile

FETCHED = datetime(2024, 6, 14, 11, 0, tzinfo=UTC)
BARS = [
    ApiBar(date(2024, 6, 3), 70000.0, 71000.0, 69500.0, 70500.0, 1_200_000),
    ApiBar(date(2024, 6, 4), 70500.0, 70800.0, 70000.0, 70200.0, 900_000),
]


def raw_file(source: str = "vendor_x") -> RawFile:
    return RawFile(
        file_id="vendor_x-vnm-1",
        source=source,
        dataset="raw",
        file_date=date(2024, 6, 4),
        sha256="0" * 64,
        path="raw/vendor_x/vnm.json",
        size_bytes=1,
        fetched_at=FETCHED,
        origin="download",
    )


def written(bars: list[ApiBar] | None = None) -> bytes:
    return write_envelope("VNM", date(2024, 6, 3), date(2024, 6, 4), BARS if bars is None else bars)


def document(**changes: Any) -> bytes:
    data = json.loads(written())
    data.update(changes)
    return json.dumps(data).encode("utf-8")


def test_the_envelope_records_symbol_range_rows_and_units() -> None:
    data = json.loads(written())

    assert data["format"] == ENVELOPE_FORMAT
    assert data["symbol"] == "VNM"
    assert (data["from"], data["to"]) == ("2024-06-03", "2024-06-04")
    assert data["unit"] == {"price": "dong", "volume": "shares"}
    assert data["bars"][0] == {
        "date": "2024-06-03",
        "open": 70000.0,
        "high": 71000.0,
        "low": 69500.0,
        "close": 70500.0,
        "volume": 1_200_000,
    }
    assert len(data["bars"]) == 2


def test_reading_gives_a_bar_batch_in_the_standard_schema() -> None:
    batch = read_envelope(written(), raw_file())

    validate_bars(batch.bars)
    assert batch.bars["symbol"].tolist() == ["VNM", "VNM"]
    assert batch.bars["date"].dt.date.tolist() == [date(2024, 6, 3), date(2024, 6, 4)]
    assert batch.bars["close"].tolist() == [70500.0, 70200.0]
    assert batch.bars["volume"].tolist() == [1_200_000, 900_000]
    assert batch.bars["derived"].tolist() == [False, False]
    assert batch.bars["source"].tolist() == ["vendor_x"] * 2
    assert batch.bars["file_id"].tolist() == ["vendor_x-vnm-1"] * 2
    assert (batch.bars["ingested_at"] == pd.Timestamp(FETCHED)).all()
    assert batch.symbol_errors == {}


def test_the_content_is_deterministic_and_has_no_timestamp() -> None:
    first, second = written(), written(list(reversed(BARS)))

    assert first == second  # thứ tự đưa vào không làm đổi nội dung
    assert b"fetched" not in first
    assert b"2024-06-14" not in first


def test_other_data_gives_other_content() -> None:
    changed = [ApiBar(date(2024, 6, 3), 70000.0, 71000.0, 69500.0, 70600.0, 1_200_000), BARS[1]]

    assert written(changed) != written()


def test_an_empty_range_is_a_valid_envelope_without_rows() -> None:
    batch = read_envelope(written([]), raw_file())

    assert len(batch.bars) == 0
    validate_bars(batch.bars)


@pytest.mark.parametrize(
    "content",
    [
        b"khong phai json",
        b"[]",
        b'{"format": "something-else@9"}',
    ],
)
def test_an_unknown_format_is_reported_clearly(content: bytes) -> None:
    with pytest.raises(SourceDataError, match="định dạng"):
        read_envelope(content, raw_file())


@pytest.mark.parametrize(
    ("changes", "reason"),
    [
        ({"unit": {"price": "nghin_dong", "volume": "shares"}}, "đơn vị"),
        ({"unit": {"price": "dong", "volume": "lot"}}, "đơn vị"),
        ({"symbol": ""}, "symbol"),
        ({"from": "03/06/2024"}, "from"),
        ({"bars": "x"}, "bars"),
        ({"bars": [{"date": "2024-06-03"}]}, "open"),
        (
            {
                "bars": [
                    {
                        "date": "2024-06-03",
                        "open": "a",
                        "high": 1,
                        "low": 1,
                        "close": 1,
                        "volume": 1,
                    }
                ]
            },
            "open",
        ),
        (
            {
                "bars": [
                    {"date": "2024-06-09", "open": 1, "high": 1, "low": 1, "close": 1, "volume": 1}
                ]
            },
            "ngoài khoảng",
        ),
    ],
)
def test_a_broken_document_is_an_error_and_no_batch_is_made(
    changes: dict[str, Any], reason: str
) -> None:
    with pytest.raises(SourceDataError, match=reason):
        read_envelope(document(**changes), raw_file())


def test_a_date_repeated_in_the_rows_is_an_error() -> None:
    twice = document(bars=json.loads(written())["bars"] * 2)

    with pytest.raises(SourceDataError, match="trùng"):
        read_envelope(twice, raw_file())
