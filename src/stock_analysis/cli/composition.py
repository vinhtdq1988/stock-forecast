"""Nơi duy nhất ghép lõi với adapter: cấu hình, nhật ký, đồng hồ, kho dữ liệu và plugin."""

import functools
import importlib
import importlib.util
import logging
import pkgutil
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from stock_analysis import registry
from stock_analysis.adapters.code_version import read_code_version
from stock_analysis.adapters.datasource.inferred_corporate_actions import (
    InferredCorporateActions,
)
from stock_analysis.adapters.datasource.manual_corporate_actions import ManualCorporateActions
from stock_analysis.adapters.scheduler.windows_task import WindowsTaskScheduler, run_schtasks
from stock_analysis.adapters.storage.artifacts import FileArtifactStore
from stock_analysis.adapters.storage.raw_store import FileRawStore
from stock_analysis.adapters.storage.run_lock import FileRunLock
from stock_analysis.adapters.storage.sqlite.repository import SqliteRepository
from stock_analysis.adapters.system_clock import SystemClock
from stock_analysis.aggregators.frame import FRAME_VERSION
from stock_analysis.config.loader import load_config
from stock_analysis.config.schema import AppConfig
from stock_analysis.config.version import (
    config_version,
    model_spec_version,
    read_versioned_files,
    snapshot,
)
from stock_analysis.core.adjustment.factors import ADJUSTMENT_VERSION
from stock_analysis.core.calendar import TradingCalendar
from stock_analysis.core.errors import ConfigError
from stock_analysis.core.forecasting import ForecastModel
from stock_analysis.core.labels import LABELS_VERSION
from stock_analysis.core.models import ConfigVersion
from stock_analysis.core.ports import Clock, JobScheduler, MarketDataSource, RunLock
from stock_analysis.indicators.engine import IndicatorEngine
from stock_analysis.logging_setup import setup_logging
from stock_analysis.pipeline.actions import ActionSources
from stock_analysis.pipeline.analyze import AnalysisSetup
from stock_analysis.pipeline.backtest import BacktestSetup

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


def build_forecast_model(config: AppConfig) -> ForecastModel:
    """Các phương pháp đang bật, cách tổng hợp và engine chỉ báo.

    Chạy hằng ngày và backtest dựng mô hình bằng cùng hàm này.
    """
    load_builtin_plugins()
    enabled = [item for item in config.analyzers if item.enabled]
    return ForecastModel(
        analyzers=tuple(
            registry.default_registry.create("analyzer", item.id, item.params) for item in enabled
        ),
        weights={item.id: item.weight for item in enabled},
        aggregator=registry.default_registry.create(
            "aggregator", config.aggregator.id, config.aggregator.params
        ),
        settings=config.aggregator,
        labels=config.labels,
        indicators=IndicatorEngine(config.indicators),
    )


def forecast_model_factory(config: AppConfig) -> Callable[[], ForecastModel]:
    """Hàm dựng mô hình gửi được sang tiến trình khác của backtest."""
    return functools.partial(build_forecast_model, config)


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

    def artifact_store(self) -> FileArtifactStore:
        return FileArtifactStore(self.base_dir / self.config.storage.artifacts_dir)

    def run_lock(self) -> RunLock:
        """Khóa chung của hai lệnh `sa run`."""
        return FileRunLock(self.base_dir / self.config.storage.artifacts_dir / "run.lock")

    def job_scheduler(self) -> JobScheduler:
        return WindowsTaskScheduler(run=run_schtasks)

    def component_versions(self, config: AppConfig | None = None) -> list[str]:
        """`id@version` của chỉ báo, phương pháp đang bật, cách tổng hợp, hàm nhãn, cách điều
        chỉnh giá và khung dự báo."""
        config = config or self.config
        used: set[tuple[str, str]] = {("aggregator", config.aggregator.id)}
        used |= {("analyzer", a.id) for a in config.analyzers if a.enabled}
        plugins = (
            f"{entry.id}@{entry.version}"
            for entry in registry.default_registry.entries()
            if entry.kind == "indicator" or (entry.kind, entry.id) in used
        )
        return sorted([*plugins, LABELS_VERSION, ADJUSTMENT_VERSION, FRAME_VERSION])

    @property
    def config_version(self) -> str:
        return config_version(self.config, self.files)

    @property
    def model_spec_version(self) -> str:
        return model_spec_version(self.config, self.component_versions())

    def analysis_setup(self, analyzers: Sequence[str] | None = None) -> AnalysisSetup:
        """Mô hình để phân tích. `analyzers` chỉ giữ các phương pháp được chọn, nên cho
        `model_spec_version` khác với cấu hình chính."""
        config = self.config
        if analyzers is not None:
            known = [item.id for item in config.analyzers]
            unknown = sorted(set(analyzers) - set(known))
            if unknown:
                raise ConfigError(
                    f"Không có phương pháp {', '.join(unknown)} trong cấu hình. "
                    f"Các phương pháp hợp lệ: {', '.join(known)}"
                )
            config = config.model_copy(
                update={
                    "analyzers": tuple(
                        item.model_copy(update={"enabled": item.id in analyzers})
                        for item in config.analyzers
                    )
                }
            )
        model = build_forecast_model(config)
        code = read_code_version(self.base_dir)
        return AnalysisSetup(
            model=model,
            config=config,
            version=self._version_of(config),
            code_commit=code.commit,
            code_dirty=code.dirty,
            index_code=config.universe.indices[0],
        )

    def backtest_setup(self) -> BacktestSetup:
        """Mô hình để backtest: cùng cấu hình và cùng cách dựng với chạy hằng ngày."""
        load_builtin_plugins()
        code = read_code_version(self.base_dir)
        return BacktestSetup(
            config=self.config,
            version=self._version_of(self.config),
            model_factory=forecast_model_factory(self.config),
            code_commit=code.commit,
            code_dirty=code.dirty,
            index_code=self.config.universe.indices[0],
        )

    def _version_of(self, config: AppConfig) -> ConfigVersion:
        return ConfigVersion(
            config_version=config_version(config, self.files),
            model_spec_version=model_spec_version(config, self.component_versions(config)),
            snapshot=snapshot(config, self.files),
            first_seen_at=self.clock.now(),
        )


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
