"""Contract test cho port `BarRepository`."""

import sqlite3
from datetime import date, datetime, timedelta

import pandas as pd
import pytest

from stock_analysis.core.bar_merge import merge_bars
from stock_analysis.core.models import Dataset, Instrument, RawFile
from stock_analysis.core.ports import BarRepository
from tests.helpers.clock import VIETNAM

FETCHED = datetime(2024, 6, 28, 21, 45, tzinfo=VIETNAM)


def raw_file(number: int, *, day: int = 28, dataset: Dataset = "raw") -> RawFile:
    digest = f"{number:064d}"
    return RawFile(
        file_id=f"csv_cafef:{dataset}:{digest[:16]}{number}",
        source="csv_cafef",
        dataset=dataset,
        file_date=date(2024, 6, day),
        sha256=digest,
        path=f"raw/{number}.zip",
        size_bytes=1,
        fetched_at=FETCHED + timedelta(minutes=number),
        origin="manual",
    )


def bars(closes: dict[str, float], file: RawFile, symbol: str = "VCB") -> pd.DataFrame:
    days = list(closes)
    values = list(closes.values())
    return pd.DataFrame(
        {
            "symbol": symbol,
            "date": pd.to_datetime(days),
            "open": values,
            "high": values,
            "low": values,
            "close": values,
            "volume": [100] * len(days),
            "derived": False,
            "source": "csv_cafef",
            "ingested_at": file.fetched_at,
            "file_id": file.file_id,
        }
    )


@pytest.fixture
def prices(repository: BarRepository) -> BarRepository:
    repository.save_instruments(
        [Instrument(symbol=s, exchange="HOSE", sector="bank") for s in ("MBB", "VCB")]
    )
    for file in (raw_file(1), raw_file(2), raw_file(3, day=20)):
        repository.save_raw_file(file)
    return repository


def save(
    repository: BarRepository,
    closes: dict[str, float],
    file: RawFile,
    *,
    adjusted: pd.DataFrame | None = None,
    symbol: str = "VCB",
) -> None:
    changes = merge_bars(repository.load_bars(symbol), bars(closes, file, symbol))
    repository.save_symbol_prices(symbol, changes, adjusted)


def test_instruments_are_stored_with_their_status(repository: BarRepository) -> None:
    active = Instrument(symbol="VCB", exchange="HOSE", sector="bank", is_vn30=True)
    repository.save_instruments([active])
    suspended = Instrument(
        symbol="VCB", exchange="HOSE", sector="bank", suspended_from=date(2024, 1, 2)
    )
    repository.save_instruments([suspended])

    assert active.status == "active"
    assert repository.load_instruments() == [suspended]
    assert repository.load_instruments()[0].status == "suspended"


def test_bars_are_read_back_in_the_canonical_schema(prices: BarRepository) -> None:
    file = raw_file(1)
    save(prices, {"2024-06-28": 92_000.0, "2024-06-27": 91_000.0}, file)

    loaded = prices.load_bars("VCB")

    expected = bars({"2024-06-27": 91_000.0, "2024-06-28": 92_000.0}, file)
    pd.testing.assert_frame_equal(loaded[expected.columns], expected, check_dtype=False)
    assert loaded["volume"].dtype == "int64"
    assert loaded["derived"].dtype == "bool"
    assert prices.load_bars("MBB").empty
    assert list(prices.load_bars("MBB").columns) == list(loaded.columns)


def test_raw_file_is_recorded_once(prices: BarRepository) -> None:
    prices.save_raw_file(raw_file(1))

    assert [f.file_id for f in prices.load_raw_files()].count(raw_file(1).file_id) == 1


def test_changed_value_keeps_the_old_one_in_history(prices: BarRepository) -> None:
    save(prices, {"2024-06-27": 91_000.0}, raw_file(1))
    save(prices, {"2024-06-27": 90_000.0}, raw_file(2))

    assert prices.load_bars("VCB")["close"].tolist() == [90_000.0]
    history = prices.load_bar_history("VCB")
    assert history["close"].tolist() == [91_000.0]
    assert history["reason"].tolist() == ["source_revision"]
    assert history["file_id"].tolist() == [raw_file(1).file_id]
    assert history["replaced_by_file_id"].tolist() == [raw_file(2).file_id]
    assert history["replaced_at"].tolist() == [raw_file(2).fetched_at.isoformat()]


def test_a_failure_leaves_no_partial_data_for_the_symbol(prices: BarRepository) -> None:
    save(prices, {"2024-06-26": 90_000.0}, raw_file(1))
    file = raw_file(2)
    changes = merge_bars(
        prices.load_bars("VCB"),
        bars({"2024-06-26": 89_000.0, "2024-06-27": 91_000.0, "2024-06-28": 92_000.0}, file),
    )
    broken = bars({"2024-06-27": 91_000.0}, raw_file(9))  # file chưa đăng ký

    with pytest.raises(sqlite3.IntegrityError):
        prices.save_symbol_prices("VCB", changes, broken)

    assert prices.load_bars("VCB")["close"].tolist() == [90_000.0]
    assert prices.load_bar_history("VCB").empty
    assert prices.load_source_adjusted("VCB", "csv_cafef").empty


def test_source_adjusted_prices_follow_the_newest_file(prices: BarRepository) -> None:
    newest, older = raw_file(2), raw_file(3, day=20)
    for file, close in ((newest, 50.0), (older, 40.0)):
        save(prices, {}, file, adjusted=bars({"2024-06-17": close}, file))

    assert prices.load_source_adjusted("VCB", "csv_cafef")["close"].tolist() == [50.0]
    save(prices, {}, raw_file(2), adjusted=bars({"2024-06-17": 55.0}, raw_file(2)))
    assert prices.load_source_adjusted("VCB", "csv_cafef")["close"].tolist() == [55.0]


def test_index_bars_are_upserted_and_counted(prices: BarRepository) -> None:
    file = raw_file(1)
    first = prices.save_index_bars("VNINDEX", bars({"2024-06-27": 1.0}, file, "VNINDEX"))
    second = prices.save_index_bars(
        "VNINDEX", bars({"2024-06-27": 2.0, "2024-06-28": 3.0}, file, "VNINDEX")
    )
    third = prices.save_index_bars("VNINDEX", bars({"2024-06-28": 3.0}, file, "VNINDEX"))

    assert [(c.inserted, c.updated, c.unchanged) for c in (first, second, third)] == [
        (1, 0, 0),
        (1, 1, 0),
        (0, 0, 1),
    ]
    assert prices.load_index_bars("VNINDEX")["close"].tolist() == [2.0, 3.0]
