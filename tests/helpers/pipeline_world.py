"""Dựng pipeline thật (nguồn CafeF, kho thô, SQLite) trên dữ liệu mẫu cho test.

Mặc định nạp toàn bộ dữ liệu mẫu (đến 18/12/2026), vì giá điều chỉnh trong đó tính theo mọi
sự kiện đến ngày ấy. Cắt ngắn file sẽ làm giá tự điều chỉnh lệch một hệ số so với nguồn.
"""

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path

from stock_analysis.adapters.datasource.csv_cafef import CsvCafefSource
from stock_analysis.adapters.datasource.inferred_corporate_actions import (
    InferredCorporateActions,
)
from stock_analysis.adapters.datasource.manual_corporate_actions import ManualCorporateActions
from stock_analysis.adapters.storage.raw_store import FileRawStore
from stock_analysis.adapters.storage.sqlite.repository import SqliteRepository
from stock_analysis.config.loader import load_config
from stock_analysis.config.schema import AppConfig
from stock_analysis.core.calendar import TradingCalendar
from stock_analysis.core.models import Dataset
from stock_analysis.pipeline.actions import ActionSources, LoadedActions, load_actions
from stock_analysis.pipeline.ingest import run_ingest
from tests.helpers.cafef_zip import build_zip
from tests.helpers.clock import VIETNAM, FakeClock

ROOT = Path(__file__).resolve().parents[2]
SYMBOLS = ["MBB", "SSI", "STB", "VCB", "VNM"]
EVERYTHING = date(2026, 12, 18)
DATASETS: tuple[Dataset, ...] = ("raw", "adjusted", "index")


@dataclass
class World:
    directory: Path
    config: AppConfig
    repository: SqliteRepository
    store: FileRawStore
    source: CsvCafefSource
    clock: FakeClock
    calendar: TradingCalendar

    @property
    def actions_file(self) -> Path:
        return self.directory / "corporate_actions.yaml"

    @property
    def reports(self) -> Path:
        return self.directory / "reports"

    def ingest(self, day: date = EVERYTHING) -> None:
        files = [build_zip(d, day, self.directory / "in" / f"{day:%Y%m%d}") for d in DATASETS]
        run_ingest(
            source=self.source,
            repository=self.repository,
            config=self.config,
            clock=self.clock,
            calendar=self.calendar,
            paths=files,
        )
        self.clock.advance(timedelta(minutes=1))

    def sources(self) -> ActionSources:
        return ActionSources(
            manual=ManualCorporateActions(self.actions_file),
            inferred=InferredCorporateActions(
                data_source=self.source,
                store=self.store,
                min_change=self.config.corporate_actions.inferred_min_change,
                cutoff=self.config.market_rules.data_cutoff_time,
                timezone=self.config.market_rules.timezone,
                cache_dir=self.directory / "cache",
            ),
            data_source=self.source,
            raw_store=self.store,
        )

    def load(self, symbols: list[str] | None = None, *, preview: bool = False) -> LoadedActions:
        return load_actions(
            self.sources(),
            repository=self.repository,
            config=self.config,
            calendar=self.calendar,
            clock=self.clock,
            symbols=SYMBOLS if symbols is None else symbols,
            preview=preview,
        )


def create_world(directory: Path) -> World:
    config = load_config(base_dir=ROOT, env={})
    calendar = TradingCalendar.from_yaml(ROOT / "config" / "holidays_vn.yaml")
    clock = FakeClock(datetime(2026, 12, 18, 22, tzinfo=VIETNAM))
    store = FileRawStore(directory / "raw")
    repository = SqliteRepository(directory / "db.sqlite")
    repository.migrate()
    source = CsvCafefSource(
        settings=config.data_source.csv_cafef,
        store=store,
        calendar=calendar,
        clock=clock,
        index_codes=config.universe.indices,
    )
    return World(directory, config, repository, store, source, clock, calendar)
