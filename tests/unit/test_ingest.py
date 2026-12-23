"""Nạp giá từ file CafeF mẫu vào cơ sở dữ liệu tạm."""

import shutil
from collections.abc import Iterator, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
from typing import Any

import pytest

from stock_analysis.adapters.datasource.csv_cafef import CsvCafefSource
from stock_analysis.adapters.storage.raw_store import FileRawStore
from stock_analysis.adapters.storage.sqlite.repository import SqliteRepository
from stock_analysis.config.loader import load_config
from stock_analysis.config.schema import AppConfig
from stock_analysis.core.calendar import TradingCalendar
from stock_analysis.core.errors import ConfigError
from stock_analysis.core.models import Dataset, FetchResult, RawFileSet
from stock_analysis.pipeline.ingest import (
    IngestReport,
    group_files,
    load_file_sets,
    missing_notes,
    record_runs,
    run_ingest,
)
from tests.helpers.cafef_zip import FIXTURES_DIR, build_zip
from tests.helpers.clock import VIETNAM, FakeClock

ROOT = Path(__file__).resolve().parents[2]
SESSION = date(2024, 6, 28)
EARLIER = date(2024, 6, 27)
SYMBOLS = ["MBB", "SSI", "STB", "VCB", "VNM"]
DATASETS: tuple[Dataset, ...] = ("raw", "adjusted", "index")


@dataclass
class World:
    config: AppConfig
    repository: SqliteRepository
    source: CsvCafefSource
    clock: FakeClock
    calendar: TradingCalendar
    directory: Path
    fetch_results: list[FetchResult] = field(default_factory=list)

    def files(
        self, day: date = SESSION, *, fixtures: Path = FIXTURES_DIR, folder: str = "in"
    ) -> list[Path]:
        return [build_zip(d, day, self.directory / folder, fixtures_dir=fixtures) for d in DATASETS]

    def ingest(self, files: Sequence[Path] | None, **options: Any) -> IngestReport:
        return run_ingest(
            source=self.source,
            repository=self.repository,
            config=self.config,
            clock=self.clock,
            calendar=self.calendar,
            paths=files,
            **options,
        )

    def closes(self, symbol: str) -> dict[date, float]:
        bars = self.repository.load_bars(symbol)
        return dict(zip(bars["date"].dt.date, bars["close"], strict=True))


@pytest.fixture
def world(tmp_path: Path) -> Iterator[World]:
    config = load_config(base_dir=ROOT, env={})
    calendar = TradingCalendar.from_yaml(ROOT / "config" / "holidays_vn.yaml")
    clock = FakeClock(datetime(2024, 6, 28, 22, tzinfo=VIETNAM))
    repository = SqliteRepository(tmp_path / "db.sqlite")
    repository.migrate()
    source = CsvCafefSource(
        settings=config.data_source.csv_cafef,
        store=FileRawStore(tmp_path / "raw"),
        calendar=calendar,
        clock=clock,
        index_codes=config.universe.indices,
    )
    yield World(config, repository, source, clock, calendar, tmp_path)
    repository.close()


def edited_fixtures(directory: Path, edit: Any) -> Path:
    """Bản sao dữ liệu mẫu, file giá gốc được sửa bởi `edit(dòng) -> dòng | None`."""
    target = directory / "fixtures"
    shutil.copytree(FIXTURES_DIR, target)
    lines = (target / "raw.csv").read_text(encoding="utf-8-sig").splitlines()
    kept = [lines[0], *(new for line in lines[1:] if (new := edit(line)) is not None)]
    (target / "raw.csv").write_text("\n".join(kept), encoding="utf-8-sig")
    return target


def break_vcb(line: str) -> str:
    return line.replace("VCB,20240628,", "VCB,20240628,x")


def by_symbol(report: IngestReport) -> dict[str, Any]:
    return {item.symbol: item for item in report.symbols}


class BrokenReader:
    """Bộ đọc không được dùng: mọi lần đọc đều lỗi."""

    id = "broken"

    def __getattr__(self, name: str) -> Any:
        raise AssertionError(f"không được gọi {name}")


def stored_file_sets(world: World) -> list[RawFileSet]:
    return group_files([world.source.add_file(path) for path in world.files()])


def test_each_file_set_is_read_by_the_source_that_made_it(world: World) -> None:
    file_sets = stored_file_sets(world)

    report = load_file_sets(
        file_sets,
        source=BrokenReader(),
        repository=world.repository,
        config=world.config,
        readers={"csv_cafef": world.source},
    )

    assert report.status == "ok"
    assert by_symbol(report)["VCB"].inserted > 0


def test_a_file_from_a_source_without_a_reader_is_an_error_naming_it(world: World) -> None:
    file_sets = stored_file_sets(world)

    with pytest.raises(ConfigError, match="csv_cafef"):
        load_file_sets(
            file_sets,
            source=world.source,
            repository=world.repository,
            config=world.config,
            readers={"other": world.source},
        )


def test_without_readers_the_given_source_reads_everything_as_before(world: World) -> None:
    report = load_file_sets(
        stored_file_sets(world),
        source=world.source,
        repository=world.repository,
        config=world.config,
    )

    assert report.status == "ok"


def test_the_run_log_names_the_source_and_what_it_did_not_have(world: World) -> None:
    [raw, _adjusted, _index] = [world.source.add_file(path) for path in world.files()]
    only_raw = RawFileSet(raw=raw)
    report = load_file_sets(
        [only_raw], source=world.source, repository=world.repository, config=world.config
    )
    report.source_id, report.notes = "csv_cafef", missing_notes(only_raw)

    record_runs(
        report,
        repository=world.repository,
        step="ingest",
        trigger="manual",
        started_at=world.clock.now(),
        clock=world.clock,
    )

    [row] = world.repository.list_runs(step="ingest", symbol="VCB")
    assert row.message is not None
    assert "nguồn: csv_cafef" in row.message
    assert "giá điều chỉnh" in row.message
    assert "chỉ số" in row.message
    assert "giá gốc" not in row.message


def test_loads_every_symbol_and_the_index(world: World) -> None:
    report = world.ingest(world.files())

    assert report.status == "ok"
    assert sorted(by_symbol(report)) == SYMBOLS
    for item in report.symbols:
        assert (item.inserted, item.updated, item.unchanged) == (
            len(world.closes(item.symbol)),
            0,
            0,
        )
        assert item.last_date == SESSION
        assert item.first_date is not None
        assert item.files
    assert [i.symbol for i in report.indices] == ["VNINDEX"]
    assert max(world.repository.load_index_bars("VNINDEX")["date"]).date() == SESSION
    assert not world.repository.load_source_adjusted("VCB", "csv_cafef").empty
    assert world.closes("VCB")[SESSION] > 1_000


def test_loading_again_changes_nothing(world: World) -> None:
    world.ingest(world.files())

    report = world.ingest(world.files())

    assert [(i.inserted, i.updated) for i in report.symbols] == [(0, 0)] * 5
    assert all(item.unchanged > 0 for item in report.symbols)


def test_each_symbol_is_recorded_in_the_run_log(world: World) -> None:
    world.ingest(world.files())

    runs = world.repository.list_runs(step="ingest")

    assert sorted(r.symbol for r in runs) == sorted([*SYMBOLS, "VNINDEX"])
    assert {(r.status, r.trigger, r.target_session) for r in runs} == {("ok", "manual", SESSION)}
    assert len({r.run_id for r in runs}) == 1


def test_one_bad_symbol_does_not_stop_the_others(world: World) -> None:
    fixtures = edited_fixtures(world.directory, break_vcb)

    report = world.ingest(world.files(fixtures=fixtures))

    assert report.status == "partial"
    assert by_symbol(report)["VCB"].errors
    assert world.closes("VCB") == {}
    assert all(world.closes(s) for s in SYMBOLS if s != "VCB")
    (failed,) = world.repository.list_runs(step="ingest", status="failed")
    assert failed.symbol == "VCB"
    assert "dòng" in str(failed.message)


def test_a_symbol_absent_from_the_file_fails(world: World) -> None:
    fixtures = edited_fixtures(
        world.directory, lambda line: None if line.startswith("VNM,") else line
    )

    report = world.ingest(world.files(fixtures=fixtures))

    assert report.status == "partial"
    assert "không có dòng nào" in by_symbol(report)["VNM"].errors[0]


def test_prices_are_not_stored_before_the_cutoff_time(world: World) -> None:
    world.clock.set(datetime(2024, 6, 28, 10, 0))  # noqa: DTZ001 - giờ Việt Nam

    report = world.ingest(world.files())

    assert max(world.closes("VCB")) == EARLIER
    assert max(world.repository.load_index_bars("VNINDEX")["date"]).date() == EARLIER
    assert max(world.repository.load_source_adjusted("VCB", "csv_cafef")["date"]).date() == EARLIER
    assert "chốt" in by_symbol(report)["VCB"].warnings[0]


def test_a_file_with_fewer_sessions_only_warns(world: World) -> None:
    world.ingest(world.files())

    report = world.ingest(world.files(EARLIER, folder="older"))

    assert report.status == "ok"
    assert max(world.closes("VCB")) == SESSION
    assert "thiếu 1 phiên" in by_symbol(report)["VCB"].warnings[0]


def test_a_revised_price_is_reported(world: World) -> None:
    world.ingest(world.files())
    fixtures = edited_fixtures(
        world.directory,
        lambda line: "VCB,20240627,1,1,1,1,1" if line.startswith("VCB,20240627,") else line,
    )

    report = world.ingest(world.files(fixtures=fixtures, folder="revised"))

    assert by_symbol(report)["VCB"].updated == 1
    assert "Nguồn sửa giá" in by_symbol(report)["VCB"].warnings[0]
    assert world.closes("VCB")[EARLIER] == 1_000.0


def test_date_range_limits_what_is_loaded(world: World) -> None:
    report = world.ingest(world.files(), date_from=date(2024, 1, 2), date_to=EARLIER)

    assert (min(world.closes("VCB")), max(world.closes("VCB"))) == (date(2024, 1, 2), EARLIER)
    assert by_symbol(report)["VCB"].warnings == []


def test_dry_run_reports_but_writes_nothing(world: World) -> None:
    report = world.ingest(world.files(), dry_run=True)

    assert by_symbol(report)["VCB"].inserted > 0
    assert world.closes("VCB") == {}
    assert world.repository.list_runs() == []
    assert world.repository.load_instruments() == []
    assert world.repository.load_raw_files() == []
    assert not (world.directory / "raw").exists()


def test_selected_symbols_only(world: World) -> None:
    report = world.ingest(world.files(), symbols=["VCB"])

    assert [i.symbol for i in report.symbols] == ["VCB"]
    assert world.closes("MBB") == {}
    with pytest.raises(ConfigError, match="ZZZ"):
        world.ingest(world.files(), symbols=["ZZZ"])


def test_waits_when_the_source_has_no_data_yet(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    added = {d: world.source.add_file(p) for d, p in zip(DATASETS, world.files(), strict=True)}
    answers = [
        FetchResult(status="not_published", reason="chưa có"),
        FetchResult(status="ready", files=RawFileSet(**added)),
    ]
    asked: list[date] = []

    def fetch(session: date) -> FetchResult:
        asked.append(session)
        return answers.pop(0)

    monkeypatch.setattr(world.source, "fetch", fetch)

    first = world.ingest(None, trigger="auto")
    assert (first.status, world.closes("VCB")) == ("waiting", {})
    assert {r.status for r in world.repository.list_runs()} == {"waiting"}

    second = world.ingest(None, trigger="auto")
    assert second.status == "ok"
    assert max(world.closes("VCB")) == SESSION
    assert asked == [SESSION, SESSION]


@pytest.mark.parametrize(
    ("now", "session"),
    [
        (datetime(2024, 6, 28, 16), SESSION),  # noqa: DTZ001 - giờ Việt Nam, đồng hồ giả
        (datetime(2024, 6, 28, 10), EARLIER),  # noqa: DTZ001 - giờ Việt Nam, đồng hồ giả
        (datetime(2024, 6, 30, 22), SESSION),  # noqa: DTZ001 - Chủ nhật
    ],
)
def test_fetch_asks_for_the_latest_closed_session(
    world: World, monkeypatch: pytest.MonkeyPatch, now: datetime, session: date
) -> None:
    asked: list[date] = []

    def fetch(day: date) -> FetchResult:
        asked.append(day)
        return FetchResult(status="failed", reason="thử")

    monkeypatch.setattr(world.source, "fetch", fetch)
    world.clock.set(now)

    report = world.ingest(None)

    assert (asked, report.status, report.message) == ([session], "failed", "thử")
    assert {r.status for r in world.repository.list_runs()} == {"failed"}


def test_suspended_symbols_are_stored_as_suspended(world: World) -> None:
    data = world.config.model_dump()
    data["universe"]["symbols"][3]["suspended_from"] = date(2024, 6, 1)
    world.config = AppConfig.model_validate(data)

    world.ingest(world.files())

    statuses = {i.symbol: i.status for i in world.repository.load_instruments()}
    assert statuses["VCB"] == "suspended"
    assert statuses["MBB"] == "active"
    assert world.closes("VCB"), "mã tạm ngừng vẫn được nạp dữ liệu đã có"
