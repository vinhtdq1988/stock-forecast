"""Nguồn giá `csv_cafef`: ghép tên file, đọc file và tải file (F1.02)."""

import time
from collections.abc import Callable, Sequence
from datetime import date
from pathlib import Path

import httpx
import pandas as pd

from stock_analysis.adapters.datasource.cafef_breadth import count_breadth
from stock_analysis.adapters.datasource.cafef_download import SOURCE_ID, CafefDownloader
from stock_analysis.adapters.datasource.cafef_names import parse_zip_name, zip_name
from stock_analysis.adapters.datasource.cafef_reader import check_file, read_file
from stock_analysis.config.schema import CsvCafefConfig
from stock_analysis.core.calendar import TradingCalendar
from stock_analysis.core.extra_data import BreadthDay
from stock_analysis.core.models import BarBatch, Dataset, FetchResult, RawFile, RawFileSet
from stock_analysis.core.ports import Clock, RawStore
from stock_analysis.registry import register_datasource

# Lưu theo UTC trong bộ nhớ; múi giờ chỉ quan trọng khi xét giờ chốt dữ liệu.
_TIMESTAMP = "datetime64[us, UTC]"


@register_datasource(SOURCE_ID)
class CsvCafefSource:
    """Ba file của CafeF: giá gốc, giá điều chỉnh và chỉ số."""

    id = SOURCE_ID
    version = "1"

    def __init__(
        self,
        *,
        settings: CsvCafefConfig,
        store: RawStore,
        calendar: TradingCalendar,
        clock: Clock,
        index_codes: Sequence[str],
        client: httpx.Client | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._settings = settings
        self._store = store
        self._clock = clock
        self._index_codes = tuple(index_codes)
        self._downloader = CafefDownloader(
            base_url=settings.base_url,
            auto_download=settings.auto_download,
            max_attempts=settings.max_attempts,
            store=store,
            calendar=calendar,
            clock=clock,
            client=client or httpx.Client(timeout=settings.timeout_seconds, follow_redirects=True),
            sleep=sleep,
            check=self._check,
        )

    def fetch(self, session: date) -> FetchResult:
        return self._downloader.fetch(session)

    def add_file(self, path: Path, *, store: bool = True) -> RawFile:
        dataset, day = parse_zip_name(path.name)
        content = path.read_bytes()
        self._check(content, dataset, day)
        if not store:
            return self._store.describe(
                path,
                source=self.id,
                dataset=dataset,
                file_date=day,
                fetched_at=self._clock.now(),
            )
        return self._store.add(
            source=self.id,
            dataset=dataset,
            file_date=day,
            file_name=zip_name(dataset, day),
            content=content,
            fetched_at=self._clock.now(),
            origin="manual",
        )

    def read_bars(self, files: RawFileSet, symbols: Sequence[str]) -> BarBatch:
        return self._read(files.raw, symbols, None)

    def read_adjusted_bars(self, files: RawFileSet, symbols: Sequence[str]) -> BarBatch:
        return self._read(files.adjusted, symbols, None)

    def read_index_bars(self, files: RawFileSet, codes: Sequence[str]) -> BarBatch:
        # Chỉ số tính bằng điểm, không đổi đơn vị.
        return self._read(files.index, codes, 1.0)

    def read_breadth(self, files: RawFileSet) -> tuple[BreadthDay, ...]:
        """Độ rộng thị trường từng phiên, đếm từ mọi cổ phiếu trong file giá điều chỉnh."""
        if files.adjusted is None:
            return ()
        return count_breadth(
            self._store.read(files.adjusted),
            files.adjusted.file_date,
            self._settings.format,
            on_bad_row=self._settings.on_bad_row,
        )

    def _check(self, content: bytes, dataset: Dataset, day: date) -> None:
        required = self._index_codes if dataset == "index" else ()
        check_file(content, dataset, day, self._settings.format, required=required)

    def _read(
        self, file: RawFile | None, symbols: Sequence[str], price_multiplier: float | None
    ) -> BarBatch:
        if file is None:
            return BarBatch(bars=_empty_bars())
        parsed = read_file(
            self._store.read(file),
            file.dataset,
            file.file_date,
            symbols,
            self._settings.format,
            on_bad_row=self._settings.on_bad_row,
            price_multiplier=price_multiplier,
        )
        return BarBatch(
            bars=_with_origin(parsed.bars, file),
            row_errors=parsed.row_errors,
            symbol_errors=parsed.symbol_errors,
            warnings=parsed.warnings,
        )


def _with_origin(bars: pd.DataFrame, file: RawFile) -> pd.DataFrame:
    """Thêm các cột cho biết dòng đến từ đâu, theo schema chuẩn."""
    ingested = pd.Series(file.fetched_at, index=bars.index, dtype=_TIMESTAMP)
    return bars.assign(
        derived=False, source=file.source, ingested_at=ingested, file_id=file.file_id
    )


def _empty_bars() -> pd.DataFrame:
    texts = {name: pd.Series(dtype="str") for name in ("symbol", "source", "file_id")}
    numbers = {name: pd.Series(dtype="float64") for name in ("open", "high", "low", "close")}
    return pd.DataFrame(
        {
            **texts,
            "date": pd.Series(dtype="datetime64[us]"),
            **numbers,
            "volume": pd.Series(dtype="int64"),
            "derived": pd.Series(dtype="bool"),
            "ingested_at": pd.Series(dtype=_TIMESTAMP),
        }
    )
