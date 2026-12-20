"""Contract test cho port `MarketDataSource`, chạy trên ba file mẫu cắt từ CafeF."""

from collections.abc import Callable
from datetime import date, datetime
from pathlib import Path

import httpx
import pandas as pd
import pytest

from stock_analysis.adapters.datasource.csv_cafef import CsvCafefSource
from stock_analysis.adapters.storage.raw_store import FileRawStore
from stock_analysis.config.loader import load_config
from stock_analysis.core.bars import validate_bars
from stock_analysis.core.calendar import TradingCalendar
from stock_analysis.core.errors import SourceDataError
from stock_analysis.core.models import Dataset, RawFileSet
from stock_analysis.core.ports import MarketDataSource
from stock_analysis.registry import default_registry
from tests.helpers.cafef_zip import build_zip
from tests.helpers.clock import VIETNAM, FakeClock

ROOT = Path(__file__).resolve().parents[2]
SESSION = date(2024, 6, 28)
SYMBOLS = ("MBB", "SSI", "STB", "VCB", "VNM")
DATASETS: tuple[Dataset, ...] = ("raw", "adjusted", "index")

SourceFactory = Callable[[Path], MarketDataSource]


def csv_cafef(directory: Path) -> MarketDataSource:
    """Nguồn CafeF có máy chủ giả phục vụ đúng ba file mẫu."""
    config = load_config(base_dir=ROOT, env={})
    files = {
        path.name: path.read_bytes()
        for path in (build_zip(d, SESSION, directory / "server") for d in DATASETS)
    }

    def server(request: httpx.Request) -> httpx.Response:
        content = files.get(request.url.path.rsplit("/", 1)[1])
        if content is None:
            return httpx.Response(404)
        headers = {"Content-Length": str(len(content))}
        body = content if request.method == "GET" else b""
        return httpx.Response(200, headers=headers, content=body)

    source: MarketDataSource = default_registry.create(
        "datasource",
        "csv_cafef",
        settings=config.data_source.csv_cafef,
        store=FileRawStore(directory / "raw"),
        calendar=TradingCalendar.from_yaml(ROOT / "config" / "holidays_vn.yaml"),
        clock=FakeClock(datetime(2024, 6, 28, 22, tzinfo=VIETNAM)),
        index_codes=("VNINDEX",),
        client=httpx.Client(transport=httpx.MockTransport(server)),
    )
    return source


SOURCES: dict[str, SourceFactory] = {"csv_cafef": csv_cafef}


@pytest.fixture(params=sorted(SOURCES))
def make(request: pytest.FixtureRequest) -> SourceFactory:
    return SOURCES[request.param]


def manual_files(source: MarketDataSource, directory: Path) -> RawFileSet:
    added = {d: source.add_file(build_zip(d, SESSION, directory / "manual")) for d in DATASETS}
    return RawFileSet(**added)


def fetched_files(source: MarketDataSource) -> RawFileSet:
    result = source.fetch(SESSION)
    assert result.status == "ready", result.reason
    assert result.files is not None
    return result.files


def read_all(source: MarketDataSource, files: RawFileSet) -> list[pd.DataFrame]:
    batches = (
        source.read_bars(files, SYMBOLS),
        source.read_adjusted_bars(files, SYMBOLS),
        source.read_index_bars(files, ("VNINDEX",)),
    )
    assert [b.symbol_errors for b in batches] == [{}, {}, {}]
    return [b.bars for b in batches]


def test_is_registered_and_declares_its_identity(make: SourceFactory, tmp_path: Path) -> None:
    source = make(tmp_path)

    assert isinstance(source, CsvCafefSource)
    assert source.id in default_registry.ids("datasource")


def test_every_table_follows_the_canonical_schema(make: SourceFactory, tmp_path: Path) -> None:
    source = make(tmp_path)
    files = fetched_files(source)
    raw, adjusted, index = read_all(source, files)

    for frame in (raw, adjusted, index):
        validate_bars(frame)
        assert not frame["derived"].any()
        assert frame["date"].max() == pd.Timestamp(SESSION)
        assert set(frame["source"]) == {source.id}
    assert set(raw["symbol"]) == set(adjusted["symbol"]) == set(SYMBOLS)
    assert files.raw is not None
    assert set(raw["file_id"]) == {files.raw.file_id}
    assert set(raw["ingested_at"]) == {files.raw.fetched_at}


def test_prices_are_in_dong_and_the_index_in_points(make: SourceFactory, tmp_path: Path) -> None:
    source = make(tmp_path)
    raw, _, index = read_all(source, fetched_files(source))

    assert raw["close"].between(1_000, 500_000).all()
    assert index["close"].between(100, 5_000).all()


def test_reading_twice_gives_the_same_result(make: SourceFactory, tmp_path: Path) -> None:
    source = make(tmp_path)
    files = fetched_files(source)

    for first, second in zip(read_all(source, files), read_all(source, files), strict=True):
        pd.testing.assert_frame_equal(first, second)


def test_manual_and_downloaded_files_give_the_same_result(
    make: SourceFactory, tmp_path: Path
) -> None:
    downloaded = make(tmp_path / "a")
    by_hand = make(tmp_path / "b")

    first = fetched_files(downloaded)
    second = manual_files(by_hand, tmp_path / "b")

    assert [f.file_id for f in first.files()] == [f.file_id for f in second.files()]
    assert [f.origin for f in second.files()] == ["manual"] * 3
    for one, other in zip(read_all(downloaded, first), read_all(by_hand, second), strict=True):
        pd.testing.assert_frame_equal(one, other)


def test_a_broken_file_is_refused_and_returns_no_rows(make: SourceFactory, tmp_path: Path) -> None:
    source = make(tmp_path)
    path = build_zip("raw", SESSION, tmp_path / "manual")
    path.write_bytes(path.read_bytes()[:100])

    with pytest.raises(SourceDataError):
        source.add_file(path)


def test_absent_dataset_gives_an_empty_table(make: SourceFactory, tmp_path: Path) -> None:
    source = make(tmp_path)

    assert source.read_bars(RawFileSet(), SYMBOLS).bars.empty


def test_check_only_does_not_store_the_file(make: SourceFactory, tmp_path: Path) -> None:
    source = make(tmp_path)
    path = build_zip("raw", SESSION, tmp_path / "manual")

    file = source.add_file(path, store=False)

    assert not (tmp_path / "raw").exists()
    assert len(source.read_bars(RawFileSet(raw=file), SYMBOLS).bars) > 0
