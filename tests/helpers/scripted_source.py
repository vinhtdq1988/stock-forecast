"""Nguồn CafeF thật, nhưng `fetch` lấy file từ dữ liệu mẫu theo kịch bản của test (không mạng)."""

from collections.abc import Collection
from dataclasses import replace
from datetime import date
from pathlib import Path

from stock_analysis.adapters.datasource.csv_cafef import CsvCafefSource
from stock_analysis.core.models import FetchResult, RawFileSet
from tests.helpers.cafef_zip import build_zip
from tests.helpers.pipeline_world import DATASETS, World

Exclusions = tuple[tuple[str, date], ...]


class ScriptedSource(CsvCafefSource):
    """`publish(D)` làm file của phiên `D` xuất hiện; `unpublish(D)` làm nó biến mất."""

    def __init__(self, world: World, directory: Path) -> None:
        super().__init__(
            settings=world.config.data_source.csv_cafef,
            store=world.store,
            calendar=world.calendar,
            clock=world.clock,
            index_codes=world.config.universe.indices,
        )
        self._directory = directory
        self._published: dict[date, Exclusions] = {}
        self.fetches: list[date] = []
        self._downloads = 0

    def publish(self, session: date, *, missing: Collection[tuple[str, date]] = ()) -> None:
        """File của `session` có từ lúc này. `missing` bỏ từng cặp (mã, ngày) khỏi file."""
        self._published[session] = tuple(missing)

    def unpublish(self, session: date) -> None:
        self._published.pop(session, None)

    def fetch(self, session: date) -> FetchResult:
        self.fetches.append(session)
        if session not in self._published:
            return FetchResult(status="not_published", reason=f"Chưa có file ngày {session}")
        self._downloads += 1
        folder = self._directory / f"download-{self._downloads}"
        files = {
            dataset: self.add_file(
                build_zip(dataset, session, folder, exclude=self._published[session])
            )
            for dataset in DATASETS
        }
        return FetchResult(status="ready", files=RawFileSet(**files))


def with_source(world: World, directory: Path) -> tuple[World, ScriptedSource]:
    """`world` dùng nguồn giả cho cả việc lấy file lẫn suy ra sự kiện."""
    source = ScriptedSource(world, directory)
    return replace(world, source=source), source
