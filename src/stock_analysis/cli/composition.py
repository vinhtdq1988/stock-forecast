"""Nơi duy nhất ghép lõi với adapter: cấu hình, nhật ký, đồng hồ, kho dữ liệu và plugin."""

import importlib
import importlib.util
import logging
import pkgutil
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from stock_analysis import registry
from stock_analysis.adapters.datasource.inferred_corporate_actions import (
    InferredCorporateActions,
)
from stock_analysis.adapters.datasource.manual_corporate_actions import ManualCorporateActions
from stock_analysis.adapters.storage.raw_store import FileRawStore
from stock_analysis.adapters.storage.sqlite.repository import SqliteRepository
from stock_analysis.adapters.system_clock import SystemClock
from stock_analysis.config.loader import load_config
from stock_analysis.config.schema import AppConfig
from stock_analysis.config.version import config_version, model_spec_version, read_versioned_files
from stock_analysis.core.calendar import TradingCalendar
from stock_analysis.core.ports import Clock, MarketDataSource
from stock_analysis.logging_setup import setup_logging
from stock_analysis.pipeline.actions import ActionSources

# Module trong các gói này tự đăng ký plugin khi được import.
BUILTIN_PLUGIN_PACKAGES = (
    "stock_analysis.adapters.datasource",
    "stock_analysis.indicators",
    "stock_analysis.analyzers",
    "stock_analysis.aggregators",
)

logger = logging.getLogger(__name__)


def load_builtin_plugins() -> None:
    for name in BUILTIN_PLUGIN_PACKAGES:
        if importlib.util.find_spec(name) is None:
            continue
        package = importlib.import_module(name)
        for module in pkgutil.iter_modules(package.__path__, f"{name}."):
            importlib.import_module(module.name)


@dataclass(frozen=True)
class AppContext:
    """Những thứ một lệnh cần dùng."""

    config: AppConfig
    files: dict[str, str | None]
    clock: Clock
    repository: SqliteRepository
    base_dir: Path

    @property
    def raw_store(self) -> FileRawStore:
        return FileRawStore(self.base_dir / self.config.storage.raw_dir)

    @property
    def calendar(self) -> TradingCalendar:
        return TradingCalendar.from_yaml(self.base_dir / self.config.market_rules.calendar_file)

    def data_source(self, source_id: str | None = None) -> MarketDataSource:
        """Nguồn giá `source_id`, mặc định là `data_source.primary`."""
        name = source_id or self.config.data_source.primary
        source: MarketDataSource = registry.create(
            "datasource",
            name,
            settings=getattr(self.config.data_source, name, None),
            store=self.raw_store,
            calendar=self.calendar,
            clock=self.clock,
            index_codes=self.config.universe.indices,
        )
        return source

    @property
    def reports_dir(self) -> Path:
        return self.base_dir / self.config.storage.artifacts_dir / "reports"

    @property
    def mismatch_notes_file(self) -> Path:
        return self.base_dir / "config" / "mismatch_notes.yaml"

    def manual_actions(self) -> ManualCorporateActions:
        return ManualCorporateActions(self.base_dir / self.config.corporate_actions.file)

    def inferred_actions(self, data_source: MarketDataSource) -> InferredCorporateActions:
        settings = getattr(self.config.data_source, data_source.id, None)
        return InferredCorporateActions(
            data_source=data_source,
            store=self.raw_store,
            min_change=self.config.corporate_actions.inferred_min_change,
            cutoff=self.config.market_rules.data_cutoff_time,
            timezone=self.config.market_rules.timezone,
            cache_dir=(
                self.base_dir / self.config.storage.artifacts_dir / "cache" / "inferred_actions"
            ),
            reader_settings="" if settings is None else settings.model_dump_json(),
        )

    def action_sources(self) -> ActionSources:
        """Hai nguồn sự kiện doanh nghiệp, dùng nguồn giá chính."""
        data_source = self.data_source()
        return ActionSources(
            manual=self.manual_actions(),
            inferred=self.inferred_actions(data_source),
            data_source=data_source,
            raw_store=self.raw_store,
        )

    def component_versions(self) -> list[str]:
        """`id@version` của chỉ báo, phương pháp đang bật và cách tổng hợp đã đăng ký."""
        used: set[tuple[str, str]] = {("aggregator", self.config.aggregator.id)}
        used |= {("analyzer", a.id) for a in self.config.analyzers if a.enabled}
        return sorted(
            f"{entry.id}@{entry.version}"
            for entry in registry.default_registry.entries()
            if entry.kind == "indicator" or (entry.kind, entry.id) in used
        )

    @property
    def config_version(self) -> str:
        return config_version(self.config, self.files)

    @property
    def model_spec_version(self) -> str:
        return model_spec_version(self.config, self.component_versions())


@contextmanager
def open_app(config_path: Path | None, *, base_dir: Path = Path(".")) -> Iterator[AppContext]:
    """Nạp cấu hình và mở mọi thứ cần thiết; đóng lại khi ra khỏi khối lệnh.

    Đường dẫn tương đối trong cấu hình được hiểu theo `base_dir`, thư mục gốc của dự án.
    """
    config = load_config(config_path, base_dir=base_dir)
    config = config.model_copy(
        update={"logging": config.logging.model_copy(update={"dir": base_dir / config.logging.dir})}
    )
    close_logging = setup_logging(config.logging, timezone=config.market_rules.timezone)
    repository = SqliteRepository(base_dir / config.storage.db_path)
    try:
        load_builtin_plugins()
        for source_id in (config.data_source.primary, *config.data_source.fallback):
            registry.default_registry.get("datasource", source_id)
        logger.debug("bắt đầu lệnh", extra={"event": "command_start"})
        yield AppContext(
            config=config,
            files=read_versioned_files(config, base_dir=base_dir),
            clock=SystemClock(config.market_rules.timezone),
            repository=repository,
            base_dir=base_dir,
        )
        logger.debug("lệnh xong", extra={"event": "command_done"})
    except Exception:
        logger.exception("lệnh thất bại", extra={"event": "command_failed"})
        raise
    finally:
        repository.close()
        close_logging()
