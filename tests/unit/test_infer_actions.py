"""Suy ra sự kiện còn thiếu từ giá gốc và giá điều chỉnh của CafeF (research.md R6)."""

import shutil
from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest

from stock_analysis.adapters.datasource.csv_cafef import CsvCafefSource
from stock_analysis.adapters.datasource.inferred_corporate_actions import (
    InferredCorporateActions,
)
from stock_analysis.adapters.storage.raw_store import FileRawStore
from stock_analysis.config.loader import load_config
from stock_analysis.core.calendar import TradingCalendar
from stock_analysis.core.models import CorporateAction, Dataset
from tests.helpers.cafef_zip import FIXTURES_DIR, build_zip
from tests.helpers.clock import VIETNAM, FakeClock

ROOT = Path(__file__).resolve().parents[2]
SYMBOLS = ["MBB", "SSI", "STB", "VCB", "VNM"]
DATASETS: tuple[Dataset, ...] = ("raw", "adjusted")
# Hai cổ tức tiền cùng ngày của VNM, hệ số 0,9664 (research.md R6).
DIVIDEND_DAY = date(2024, 9, 24)
EARLY = date(2024, 9, 30)
LATE = date(2025, 3, 12)
# Ngày cuối của dữ liệu mẫu, tức toàn bộ lịch sử.
EVERYTHING = date(2026, 12, 18)


@dataclass
class World:
    directory: Path
    store: FileRawStore
    source: CsvCafefSource
    clock: FakeClock

    def add(self, day: date, fixtures: Path = FIXTURES_DIR, folder: str = "in") -> None:
        for dataset in DATASETS:
            path = build_zip(dataset, day, self.directory / folder, fixtures_dir=fixtures)
            self.source.add_file(path)
        self.clock.advance(timedelta(minutes=1))

    def inferred(self, min_change: float = 0.002) -> InferredCorporateActions:
        config = load_config(base_dir=ROOT, env={})
        return InferredCorporateActions(
            data_source=self.source,
            store=self.store,
            min_change=min_change,
            cutoff=config.market_rules.data_cutoff_time,
            timezone=config.market_rules.timezone,
            cache_dir=self.directory / "cache",
        )

    def actions(self, min_change: float = 0.002) -> dict[tuple[str, date], CorporateAction]:
        batch = self.inferred(min_change).load(SYMBOLS)
        return {(a.symbol, a.ex_date): a for a in batch.actions}


@pytest.fixture
def world(tmp_path: Path) -> World:
    config = load_config(base_dir=ROOT, env={})
    store = FileRawStore(tmp_path / "raw")
    clock = FakeClock(datetime(2025, 3, 12, 22, tzinfo=VIETNAM))
    source = CsvCafefSource(
        settings=config.data_source.csv_cafef,
        store=store,
        calendar=TradingCalendar.from_yaml(ROOT / "config" / "holidays_vn.yaml"),
        clock=clock,
        index_codes=config.universe.indices,
    )
    return World(tmp_path, store, source, clock)


def scaled_adjusted(directory: Path, symbol: str, before: date, factor: float) -> Path:
    """Bản sao dữ liệu mẫu, giá điều chỉnh của `symbol` trước ngày `before` nhân `factor`."""
    target = directory / "scaled"
    shutil.copytree(FIXTURES_DIR, target)
    lines = (target / "adjusted.csv").read_text(encoding="utf-8-sig").splitlines()
    result = [lines[0]]
    for line in lines[1:]:
        fields = line.split(",")
        if fields[0] == symbol and fields[1] < f"{before:%Y%m%d}":
            fields[2:6] = [f"{float(value) * factor:.4f}" for value in fields[2:6]]
        result.append(",".join(fields))
    (target / "adjusted.csv").write_text("\n".join(result), encoding="utf-8-sig")
    return target


def test_every_event_day_since_2015_is_found(world: World) -> None:
    world.clock.set(datetime(2026, 12, 18, 22, tzinfo=VIETNAM))
    world.add(EVERYTHING)

    found = world.actions()

    since_2015 = Counter(symbol for symbol, day in found if day >= date(2015, 1, 1))
    assert since_2015 == {"MBB": 18, "SSI": 16, "STB": 1, "VCB": 11, "VNM": 31}


def test_an_undeclared_dividend_is_inferred_on_the_right_day(world: World) -> None:
    world.add(LATE)

    found = world.actions()

    event = found["VNM", DIVIDEND_DAY]
    assert event.factor == pytest.approx(0.9664, rel=1e-3)
    assert (event.type, event.source, event.verified) == ("inferred", "csv_cafef", False)
    assert ("VNM", DIVIDEND_DAY - timedelta(days=1)) not in found


def test_changes_smaller_than_the_threshold_are_ignored(world: World) -> None:
    world.add(LATE)

    found = world.actions(min_change=0.05)

    assert ("VNM", DIVIDEND_DAY) not in found
    assert ("VCB", date(2025, 3, 12)) in found


def test_the_factor_comes_from_the_earliest_file_showing_the_change(world: World) -> None:
    world.add(EARLY, folder="early")
    before = world.actions()["VNM", DIVIDEND_DAY].factor
    # File sau cho hệ số khác ở ngày cũ, và có thêm một sự kiện mới.
    world.add(LATE, scaled_adjusted(world.directory, "VNM", DIVIDEND_DAY, 0.99), "late")

    after = world.actions()

    assert after["VNM", DIVIDEND_DAY].factor == before
    assert ("VCB", date(2025, 3, 12)) in after


def test_a_second_run_uses_the_cache_instead_of_reading_files(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    world.add(LATE)
    first = world.actions()

    def forbidden(*args: object) -> None:
        raise AssertionError("không được đọc lại file gốc")

    monkeypatch.setattr(world.source, "read_bars", forbidden)
    monkeypatch.setattr(world.source, "read_adjusted_bars", forbidden)

    assert world.actions() == first


def test_no_stored_files_means_no_events(world: World) -> None:
    assert world.actions() == {}
