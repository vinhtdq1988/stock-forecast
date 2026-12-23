"""Nguồn CafeF thật, nhưng `fetch` lấy file từ dữ liệu mẫu theo kịch bản của test (không mạng)."""

from collections.abc import Collection
from dataclasses import dataclass, replace
from datetime import date
from pathlib import Path

from stock_analysis.adapters.datasource.csv_cafef import CsvCafefSource
from stock_analysis.adapters.storage.raw_store import FileRawStore
from stock_analysis.adapters.storage.sqlite.repository import SqliteRepository
from stock_analysis.config.loader import load_config
from stock_analysis.core.calendar import TradingCalendar
from stock_analysis.core.models import FetchResult, RawFileSet
from tests.helpers.cafef_zip import build_zip
from tests.helpers.clock import FakeClock
from tests.helpers.pipeline_world import DATASETS, ROOT, World

Exclusions = tuple[tuple[str, date], ...]


@dataclass(frozen=True)
class Script:
    """Điều nguồn làm khi được hỏi một phiên."""

    status: str = "ready"  # ready, failed hoặc not_published
    reason: str | None = None
    exclude: Exclusions = ()
    # Loại file nguồn không có (giả lập nguồn thiếu chỉ số hoặc giá điều chỉnh).
    omit: tuple[str, ...] = ()


class ScriptedSource(CsvCafefSource):
    """`publish(D)` làm file của phiên `D` xuất hiện; `unpublish(D)` làm nó biến mất.

    `fail(D)` làm phiên `D` trả `failed`. `source_id` đặt tên khác để dựng nguồn dự phòng.
    """

    def __init__(self, world: World, directory: Path, *, source_id: str | None = None) -> None:
        super().__init__(
            settings=world.config.data_source.csv_cafef,
            store=world.store,
            calendar=world.calendar,
            clock=world.clock,
            index_codes=world.config.universe.indices,
        )
        if source_id is not None:
            self.id = source_id
        self._directory = directory
        self._scripts: dict[date, Script] = {}
        self.fetches: list[date] = []
        self._downloads = 0

    @property
    def calls(self) -> int:
        """Số lần `fetch` được gọi."""
        return len(self.fetches)

    def publish(
        self,
        session: date,
        *,
        missing: Collection[tuple[str, date]] = (),
        omit: Collection[str] = (),
    ) -> None:
        """File của `session` có từ lúc này. `missing` bỏ từng cặp (mã, ngày) khỏi file;
        `omit` bỏ hẳn một loại file (ví dụ `index`, `adjusted`)."""
        self._scripts[session] = Script("ready", None, tuple(missing), tuple(omit))

    def fail(self, session: date, reason: str = "HTTP 503") -> None:
        """Phiên `session` trả `failed`."""
        self._scripts[session] = Script("failed", reason)

    def unpublish(self, session: date) -> None:
        self._scripts.pop(session, None)

    def fetch(self, session: date) -> FetchResult:
        self.fetches.append(session)
        script = self._scripts.get(session)
        if script is None or script.status == "not_published":
            return FetchResult(status="not_published", reason=f"Chưa có file ngày {session}")
        if script.status == "failed":
            return FetchResult(status="failed", reason=script.reason)
        self._downloads += 1
        folder = self._directory / f"download-{self.id}-{self._downloads}"
        files = {
            dataset: self.add_file(build_zip(dataset, session, folder, exclude=script.exclude))
            for dataset in DATASETS
            if dataset not in script.omit
        }
        return FetchResult(status="ready", files=RawFileSet(**files))


def with_source(world: World, directory: Path) -> tuple[World, ScriptedSource]:
    """`world` dùng nguồn giả cho cả việc lấy file lẫn suy ra sự kiện."""
    source = ScriptedSource(world, directory)
    return replace(world, source=source), source


def shell_world(temp_config: Path, workdir: Path, clock: FakeClock) -> World:
    """`World` chỉ để dựng nguồn giả cho test CLI: dùng kho thô và cấu hình của lệnh, không có
    nguồn giá. Gọi `shell.repository.close()` khi xong."""
    config = load_config(temp_config, base_dir=ROOT, env={})
    return World(
        directory=workdir,
        config=config,
        repository=SqliteRepository(workdir / "unused.sqlite"),
        store=FileRawStore(workdir / "raw"),
        source=None,  # type: ignore[arg-type]  # cố ý không có nguồn giá
        clock=clock,
        calendar=TradingCalendar.from_yaml(ROOT / "config" / "holidays_vn.yaml"),
    )


def backup_source(world: World, directory: Path, source_id: str = "backup") -> ScriptedSource:
    """Nguồn dự phòng giả: cùng dữ liệu mẫu, khác `id`, nên cột `source` phân biệt được."""
    return ScriptedSource(world, directory, source_id=source_id)
