"""Nơi duy nhất ghép lõi với adapter: cấu hình, nhật ký, đồng hồ, kho dữ liệu và plugin."""

import functools
import importlib
import importlib.util
import inspect
import logging
import os
import pkgutil
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from stock_analysis import registry
from stock_analysis.adapters.backup.restic import (
    BACKUP_VARIABLES,
    PASSWORD_VARIABLE,
    REPOSITORY_VARIABLE,
    ResticBackupStore,
    subprocess_runner,
)
from stock_analysis.adapters.code_version import read_code_version
from stock_analysis.adapters.datasource.inferred_corporate_actions import (
    InferredCorporateActions,
)
from stock_analysis.adapters.datasource.manual_corporate_actions import ManualCorporateActions
from stock_analysis.adapters.scheduler.windows_task import WindowsTaskScheduler, run_schtasks
from stock_analysis.adapters.storage.artifacts import FileArtifactStore
from stock_analysis.adapters.storage.raw_store import FileRawStore
from stock_analysis.adapters.storage.run_lock import FileRunLock
from stock_analysis.adapters.storage.signal_cache import FileSignalCache
from stock_analysis.adapters.storage.sqlite.repository import RequestRepository, SqliteRepository
from stock_analysis.adapters.system_clock import SystemClock
from stock_analysis.adapters.system_probe import SystemDiskProbe
from stock_analysis.aggregators.frame import FRAME_VERSION
from stock_analysis.config.loader import load_config
from stock_analysis.config.schema import AppConfig
from stock_analysis.config.version import (
    config_version,
    model_spec_version,
    read_versioned_files,
    snapshot,
)
from stock_analysis.core import run_context
from stock_analysis.core.adjustment.factors import ADJUSTMENT_VERSION
from stock_analysis.core.calendar import TradingCalendar
from stock_analysis.core.errors import ConfigError, ConfigIssue
from stock_analysis.core.explain import ExplainTemplates
from stock_analysis.core.forecasting import ForecastModel
from stock_analysis.core.labels import LABELS_VERSION
from stock_analysis.core.learned import DriftReference
from stock_analysis.core.models import ConfigVersion, Direction
from stock_analysis.core.ports import (
    BackupStore,
    Clock,
    CorporateActionSource,
    DiskProbe,
    Exporter,
    JobScheduler,
    MarketDataSource,
    RunLock,
)
from stock_analysis.indicators.engine import IndicatorEngine
from stock_analysis.logging_setup import setup_logging
from stock_analysis.pipeline.actions import ActionSources
from stock_analysis.pipeline.analyze import AnalysisSetup
from stock_analysis.pipeline.backtest import BacktestSetup
from stock_analysis.pipeline.backup import BackupResult, run_backup
from stock_analysis.pipeline.drift import DriftResult, calibrate, run_drift
from stock_analysis.pipeline.ingest import latest_session
from stock_analysis.pipeline.learn import LearnResult, run_learn
from stock_analysis.pipeline.monitor import MonitorResult, run_monitor
from stock_analysis.pipeline.reconcile import ReconcileOutcome, run_reconcile
from stock_analysis.pipeline.report import ReportResult, run_report
from stock_analysis.pipeline.scorecard import ScorecardResult, run_scorecard
from stock_analysis.pipeline.steps import PostStep, StepContext, StepOutcome
from stock_analysis.plugin_discovery import discover_plugins
from stock_analysis.reporting.locales import explain_templates, load_locales, reason_codes_of
from stock_analysis.web.context import DashboardContext
from stock_analysis.web.settings import DashboardCredentials

# Module trong các gói này tự đăng ký plugin khi được import.
BUILTIN_PLUGIN_PACKAGES = (
    "stock_analysis.adapters.datasource",
    "stock_analysis.indicators",
    "stock_analysis.analyzers",
    "stock_analysis.aggregators",
    "stock_analysis.reporting.exporters",
)
# Plugin thêm ngoài, tính từ thư mục gốc của dự án.
PLUGINS_DIR = Path("plugins")

logger = logging.getLogger(__name__)


def load_builtin_plugins() -> None:
    for name in BUILTIN_PLUGIN_PACKAGES:
        if importlib.util.find_spec(name) is None:
            continue
        package = importlib.import_module(name)
        for module in pkgutil.iter_modules(package.__path__, f"{name}."):
            importlib.import_module(module.name)


def load_plugins(plugins_dir: Path) -> None:
    """Plugin có sẵn trước, rồi plugin trong `plugins_dir` và entry point."""
    load_builtin_plugins()
    discover_plugins(plugins_dir)


def check_plugins(config: AppConfig) -> None:
    """Mọi `id` trong cấu hình phải tồn tại, và tham số của plugin đang dùng phải đúng.

    Gọi lúc khởi động, để lỗi không lộ ra giữa chừng. Phương pháp đang tắt không được khởi tạo.
    """
    issues: list[ConfigIssue] = []

    def check(path: str, action: Callable[[], object]) -> bool:
        try:
            action()
        except ConfigError as error:
            issues.append(ConfigIssue(path, _without_values(error)))
            return False
        except Exception as error:  # hàm khởi tạo của plugin ngoài
            issues.append(ConfigIssue(path, f"{type(error).__name__}: {error}"))
            return False
        return True

    plugins = registry.default_registry
    for position, item in enumerate(config.analyzers):
        path = f"analyzers.{position}"
        found = check(f"{path}.id", functools.partial(plugins.get, "analyzer", item.id))
        if found and item.enabled:
            check(
                f"{path}.params",
                functools.partial(plugins.create, "analyzer", item.id, item.params),
            )

    aggregator = config.aggregator
    if check("aggregator.id", functools.partial(plugins.get, "aggregator", aggregator.id)):
        check(
            "aggregator.params",
            functools.partial(plugins.create, "aggregator", aggregator.id, aggregator.params),
        )

    for name, params in config.indicators.items():
        path = f"indicators.{name}"
        if check(path, functools.partial(plugins.create, "indicator", name, params)):
            defaults = plugins.get("indicator", name).factory.defaults
            issues += [
                ConfigIssue(f"{path}.{key}", reason)
                for key, value in params.items()
                if (reason := _wrong_type(defaults[key], value))
            ]

    sources = [("data_source.primary", config.data_source.primary)]
    sources += [
        (f"data_source.fallback.{position}", name)
        for position, name in enumerate(config.data_source.fallback)
    ]
    for path, name in sources:
        check(path, functools.partial(plugins.get, "datasource", name))

    if issues:
        raise ConfigError("Cấu hình plugin không hợp lệ:", issues)


def _without_values(error: ConfigError) -> str:
    """Lý do lỗi, không kèm giá trị đã nhập: tham số của plugin có thể là bí mật (FR-041)."""
    cause = error.__cause__
    if not isinstance(cause, ValidationError):
        return error.message
    return "; ".join(
        f"{'.'.join(str(part) for part in detail['loc'])}: {detail['msg']}"
        for detail in cause.errors()
    )


def _wrong_type(default: Any, value: Any) -> str | None:
    """Tham số chỉ báo phải cùng kiểu với giá trị mặc định; số thực nhận cả số nguyên."""
    if isinstance(default, bool):
        return None if isinstance(value, bool) else "phải là true hoặc false"
    if isinstance(default, int):
        return None if type(value) is int else "phải là số nguyên"
    if isinstance(default, float):
        return None if type(value) in (int, float) else "phải là số"
    return None


def build_forecast_model(config: AppConfig, plugins_dir: Path | None = None) -> ForecastModel:
    """Các phương pháp đang bật, cách tổng hợp và engine chỉ báo.

    Chạy hằng ngày và backtest dựng mô hình bằng cùng hàm này.
    """
    load_plugins(PLUGINS_DIR if plugins_dir is None else plugins_dir)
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


def forecast_model_factory(
    config: AppConfig, plugins_dir: Path | None = None
) -> Callable[[], ForecastModel]:
    """Hàm dựng mô hình gửi được sang tiến trình khác của backtest."""
    return functools.partial(build_forecast_model, config, plugins_dir)


@dataclass(frozen=True)
class AppContext:
    """Những thứ một lệnh cần dùng."""

    config: AppConfig
    files: dict[str, str | None]
    clock: Clock
    repository: SqliteRepository
    base_dir: Path

    @property
    def plugins_dir(self) -> Path:
        return self.base_dir / PLUGINS_DIR

    @property
    def raw_store(self) -> FileRawStore:
        return FileRawStore(self.base_dir / self.config.storage.raw_dir)

    @property
    def calendar(self) -> TradingCalendar:
        return TradingCalendar.from_yaml(self.base_dir / self.config.market_rules.calendar_file)

    def data_source(self, source_id: str | None = None) -> MarketDataSource:
        """Nguồn giá `source_id`, mặc định là `data_source.primary`."""
        name = source_id or self.config.data_source.primary
        dependencies: dict[str, Any] = {
            "settings": getattr(self.config.data_source, name, None),
            "store": self.raw_store,
            "calendar": self.calendar,
            "clock": self.clock,
            "index_codes": self.config.universe.indices,
        }
        # `symbols` là phụ thuộc tùy chọn: chỉ adapter khai báo nó (nguồn API) mới nhận, nên
        # plugin đã có không phải sửa.
        factory = registry.default_registry.get("datasource", name).factory
        if "symbols" in inspect.signature(factory).parameters:
            dependencies["symbols"] = tuple(item.symbol for item in self.config.universe.symbols)
        source: MarketDataSource = registry.create("datasource", name, **dependencies)
        return source

    def fallback_sources(self) -> list[MarketDataSource]:
        """Các nguồn dự phòng theo đúng thứ tự `data_source.fallback`; rỗng khi không có."""
        return [self.data_source(name) for name in self.config.data_source.fallback]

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

    def external_actions(self) -> CorporateActionSource | None:
        """Sự kiện doanh nghiệp của nguồn đang bật (chính, rồi dự phòng) khai báo có sự kiện.

        Adapter khai báo bằng phương thức `external_actions()` trả về một `CorporateActionSource`.
        Không nguồn nào khai báo thì trả `None` (FR-022, tiêu chí 5).
        """
        for source in [self.data_source(), *self.fallback_sources()]:
            factory = getattr(source, "external_actions", None)
            if callable(factory):
                actions: CorporateActionSource = factory()
                return actions
        return None

    def action_sources(self) -> ActionSources:
        """Các nguồn sự kiện doanh nghiệp, dùng nguồn giá chính."""
        data_source = self.data_source()
        return ActionSources(
            manual=self.manual_actions(),
            inferred=self.inferred_actions(data_source),
            data_source=data_source,
            raw_store=self.raw_store,
            external=self.external_actions(),
        )

    def artifact_store(self) -> FileArtifactStore:
        return FileArtifactStore(self.base_dir / self.config.storage.artifacts_dir)

    def run_lock(self) -> RunLock:
        """Khóa chung của hai lệnh `sa run`."""
        return FileRunLock(self.base_dir / self.config.storage.artifacts_dir / "run.lock")

    def job_scheduler(self) -> JobScheduler:
        return WindowsTaskScheduler(run=run_schtasks)

    def disk_probe(self) -> DiskProbe:
        """Đo đĩa chứa thư mục dữ liệu (nơi đặt cơ sở dữ liệu)."""
        return SystemDiskProbe((self.base_dir / self.config.storage.db_path).parent)

    def monitor(self, **changes: Any) -> MonitorResult:
        """Chạy bước `monitor` ngay với cấu hình và đồng hồ của lệnh."""
        arguments: dict[str, Any] = {
            "repository": self.repository,
            "config": self.config,
            "calendar": self.calendar,
            "clock": self.clock,
            "disk": self.disk_probe(),
            "current_version": self.model_spec_version,
            "backup_max_age_hours": self.backup_max_age_hours,
        }
        return run_monitor(**{**arguments, **changes})

    @property
    def backup_max_age_hours(self) -> int | None:
        """Tuổi tối đa của bản sao lưu gần nhất; `None` khi sao lưu bị tắt."""
        backup = self.config.backup
        return backup.max_age_hours if backup.enabled else None

    def backup_store(self) -> BackupStore:
        """Kho `restic`; địa chỉ kho và mật khẩu chỉ lấy từ môi trường, không từ cấu hình.

        Thiếu biến nào thì báo tên biến đó (không bao giờ in giá trị của biến đã có).
        """
        missing = [name for name in BACKUP_VARIABLES if not os.environ.get(name)]
        if missing:
            raise ConfigError(
                f"Thiếu biến môi trường {', '.join(missing)} cho kho sao lưu. "
                "Đặt biến này ở máy chủ, không ghi vào cấu hình."
            )
        return ResticBackupStore(
            run=subprocess_runner,
            repository=os.environ[REPOSITORY_VARIABLE],
            password=os.environ[PASSWORD_VARIABLE],
        )

    def backup(self, **changes: Any) -> BackupResult:
        """Sao lưu ngay với cấu hình và đồng hồ của lệnh."""
        arguments: dict[str, Any] = {
            "repository": self.repository,
            "store": self.backup_store(),
            "config": self.config,
            "base_dir": self.base_dir,
            "clock": self.clock,
        }
        return run_backup(**{**arguments, **changes})

    def scorecard(self, **changes: Any) -> ScorecardResult:
        """Tính và lưu bảng điểm của dự báo thật ngay với cấu hình và đồng hồ của lệnh."""
        arguments: dict[str, Any] = {
            "repository": self.repository,
            "artifacts": self.artifact_store(),
            "config": self.config,
            "clock": self.clock,
            "code_version": read_code_version(self.base_dir).commit,
        }
        return run_scorecard(**{**arguments, **changes})

    def reconcile(self, **changes: Any) -> ReconcileOutcome:
        """Đối chiếu các nguồn ngay với cấu hình và đồng hồ của lệnh.

        Mặc định so nguồn chính với từng nguồn dự phòng (`sources` ghi đè được).
        """
        arguments: dict[str, Any] = {
            "store": self.raw_store,
            "repository": self.repository,
            "config": self.config,
            "calendar": self.calendar,
            "clock": self.clock,
            "reports_dir": self.reports_dir,
        }
        if "sources" not in changes:
            arguments["sources"] = [self.data_source(), *self.fallback_sources()]
        return run_reconcile(**{**arguments, **changes})

    def exporters(self) -> list[tuple[str, Exporter]]:
        """Mọi kênh xuất báo cáo đã đăng ký (có sẵn và từ `plugins/`), theo thứ tự `id`."""
        load_plugins(self.plugins_dir)
        plugins = registry.default_registry
        return [(name, plugins.create("exporter", name)) for name in plugins.ids("exporter")]

    def report(self, **changes: Any) -> ReportResult:
        """Dựng và ghi báo cáo hằng ngày ngay với cấu hình và đồng hồ của lệnh."""
        exporters = self.exporters()  # nạp plugin trước: mẫu câu cần mã lý do của các phương pháp
        arguments: dict[str, Any] = {
            "repository": self.repository,
            "config": self.config,
            "clock": self.clock,
            "locales": load_locales(),
            "templates": self.explain_templates(),
            "reports_dir": self.reports_dir,
            "exporters": exporters,
        }
        return run_report(**{**arguments, **changes})

    def drift(self, *, session: date | None = None) -> DriftResult:
        """Kiểm drift và việc nguồn sửa giá của `session` (mặc định: phiên gần nhất)."""
        return run_drift(
            repository=self.repository,
            config=self.config,
            calendar=self.calendar,
            clock=self.clock,
            session=session or latest_session(self.clock, self.calendar, self.config),
            current_version=self.model_spec_version,
        )

    def signal_cache(self) -> FileSignalCache:
        """Bộ đệm tín hiệu dùng chung cho tái học và hiệu chỉnh ngưỡng drift."""
        return FileSignalCache(
            self.base_dir / self.config.storage.artifacts_dir / "cache" / "signals"
        )

    def calibrate_drift(self) -> DriftReference | None:
        """Đặt ngưỡng drift từ dữ liệu phát triển; `None` khi chưa đủ dữ liệu."""
        return calibrate(
            self.analysis_setup(),
            repository=self.repository,
            calendar=self.calendar,
            clock=self.clock,
            cache=self.signal_cache(),
            model_factory=forecast_model_factory(self.config, self.plugins_dir),
            session=latest_session(self.clock, self.calendar, self.config),
        )

    def learn(self, *, session: date | None = None, **changes: Any) -> LearnResult:
        """Tái học ngay với cấu hình và đồng hồ của lệnh; mặc định tính đến phiên gần nhất."""
        arguments: dict[str, Any] = {
            "repository": self.repository,
            "calendar": self.calendar,
            "clock": self.clock,
            "cache": self.signal_cache(),
            "model_factory": forecast_model_factory(self.config, self.plugins_dir),
            "session": session or latest_session(self.clock, self.calendar, self.config),
            "run_id": run_context.current().run_id or run_context.start_run(),
        }
        return run_learn(self.analysis_setup(), **{**arguments, **changes})

    def post_steps(self) -> list[PostStep]:
        """Các bước phụ của pipeline hằng ngày: `monitor` (kèm scorecard), `learn` khi bật tự học,
        rồi `report`."""

        def monitor(context: StepContext) -> StepOutcome:
            # Drift chạy trước để `run_monitor` thấy số đo của phiên này; scorecard chạy sau. Mỗi
            # phần cô lập lỗi: lỗi của phần này không làm mất phần kia, rồi bước báo lỗi để dòng
            # `pipeline_runs` ghi `failed`.
            done: list[str] = []
            problems: list[str] = []
            parts: list[tuple[str, Callable[[], str]]] = [
                ("monitor", lambda: self.monitor(trigger=context.trigger).summary),
                ("scorecard", lambda: self.scorecard().summary),
            ]
            if context.notify:  # chạy bù ngày cũ không nói gì về tình trạng hiện tại
                parts.insert(0, ("drift", lambda: self.drift(session=context.session).summary))
            for name, part in parts:
                try:
                    done.append(part())
                except Exception as error:  # cô lập lỗi từng phần của bước phụ
                    logger.exception(
                        "phần %s của bước monitor lỗi", name, extra={"event": "monitor_part_failed"}
                    )
                    problems.append(f"{name}: {type(error).__name__}: {error}")
            if problems:
                raise RuntimeError("; ".join([*problems, *done]))
            return StepOutcome("; ".join(done))

        def report(context: StepContext) -> StepOutcome:
            result = self.report(session=context.session)
            if result.errors:
                # Báo cáo vẫn được ghi; dòng `pipeline_runs` báo `failed` để người vận hành thấy.
                raise RuntimeError("; ".join([*result.errors.values(), result.summary]))
            return StepOutcome(result.summary)

        def reconcile(context: StepContext) -> StepOutcome:
            # Chạy bù (`notify = False`) chỉ so dữ liệu đã có trong kho thô, không gọi mạng.
            outcome = self.reconcile(
                symbols=list(context.symbols) or None, date_to=context.session, fetch=context.notify
            )
            if outcome.errors and not outcome.results:
                raise RuntimeError("; ".join([*outcome.errors.values(), outcome.summary]))
            return StepOutcome(outcome.summary)

        def learn(context: StepContext) -> StepOutcome:
            return StepOutcome(self.learn(session=context.session, run_id=context.run_id).message)

        steps = [PostStep("monitor", monitor), PostStep("report", report)]
        if self.config.learning.enabled:
            steps.insert(1, PostStep("learn", learn))
        # Đối chiếu cần ít nhất hai nguồn nên chỉ bật khi có nguồn dự phòng.
        if self.config.reconcile.enabled and self.config.data_source.fallback:
            steps.insert(0, PostStep("reconcile", reconcile))
        return steps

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
        config = self._structure(analyzers)
        model = build_forecast_model(config, self.plugins_dir)
        code = read_code_version(self.base_dir)
        return AnalysisSetup(
            model=model,
            config=config,
            version=self._version_of(config),
            code_commit=code.commit,
            code_dirty=code.dirty,
            index_code=config.universe.indices[0],
            templates=self.explain_templates(),
        )

    def explain_templates(self) -> ExplainTemplates:
        """Mẫu câu giải thích hai ngôn ngữ, kèm hướng của mọi mã lý do mà các phương pháp đã
        đăng ký khai báo trong `REASON_CODES`."""
        directions: dict[str, Direction] = {}
        for entry in registry.default_registry.entries("analyzer"):
            directions |= reason_codes_of(entry.factory)
        return explain_templates(load_locales(), directions)

    def _structure(self, analyzers: Sequence[str] | None) -> AppConfig:
        """Cấu hình chỉ bật các phương pháp `analyzers` (kể cả phương pháp đang tắt).

        `None` giữ nguyên cấu hình. Mã lạ là `ConfigError`, nêu các mã hợp lệ.
        """
        config = self.config
        if analyzers is None:
            return config
        known = [item.id for item in config.analyzers]
        unknown = sorted(set(analyzers) - set(known))
        if unknown:
            raise ConfigError(
                f"Không có phương pháp {', '.join(unknown)} trong cấu hình. "
                f"Các phương pháp hợp lệ: {', '.join(known)}"
            )
        return config.model_copy(
            update={
                "analyzers": tuple(
                    item.model_copy(update={"enabled": item.id in analyzers})
                    for item in config.analyzers
                )
            }
        )

    def _with_params(self, config: AppConfig, analyzer: str, point: dict[str, Any]) -> AppConfig:
        """Ghi đè tham số của một phương pháp. Giá trị trùng giá trị đang dùng thì không ghi, để
        cấu trúc không đổi mã chỉ vì viết rõ một giá trị mặc định."""
        items = []
        for item in config.analyzers:
            if item.id != analyzer:
                items.append(item)
                continue
            params_type = registry.default_registry.get("analyzer", item.id).factory.Params
            current = params_type.model_validate(item.params).model_dump(mode="json")
            changes = {key: value for key, value in point.items() if current[key] != value}
            items.append(item.model_copy(update={"params": {**item.params, **changes}}))
        return config.model_copy(update={"analyzers": tuple(items)})

    def variant_spec(
        self,
        analyzers: Sequence[str],
        overrides: tuple[str, dict[str, Any]] | None = None,
    ) -> str:
        """`model_spec_version` của cấu trúc chỉ bật các phương pháp `analyzers`; `overrides` là
        (phương pháp, tham số ghi đè) của một điểm lưới."""
        config = self._structure(analyzers)
        if overrides is not None:
            config = self._with_params(config, *overrides)
        return model_spec_version(config, self.component_versions(config))

    def _grid_factory(self, analyzer: str, point: dict[str, Any]) -> Callable[[], ForecastModel]:
        """Mô hình chỉ có phương pháp `analyzer` với tham số của một điểm lưới."""
        config = self._with_params(self._structure([analyzer]), analyzer, point)
        return forecast_model_factory(config, self.plugins_dir)

    def backtest_setup(self, analyzers: Sequence[str] | None = None) -> BacktestSetup:
        """Mô hình để backtest: cùng cấu hình và cùng cách dựng với chạy hằng ngày.

        `analyzers` chỉ giữ các phương pháp được chọn (giống `analysis_setup`), nên cho
        `model_spec_version` khác với cấu hình chính.
        """
        load_plugins(self.plugins_dir)
        config = self._structure(analyzers)
        code = read_code_version(self.base_dir)
        return BacktestSetup(
            config=config,
            version=self._version_of(config),
            model_factory=forecast_model_factory(config, self.plugins_dir),
            code_commit=code.commit,
            code_dirty=code.dirty,
            index_code=config.universe.indices[0],
            variant_spec=self.variant_spec,
            grid_factory=self._grid_factory,
        )

    @contextmanager
    def dashboard_repository(self) -> Iterator[SqliteRepository]:
        """Một kết nối chỉ đọc cho một yêu cầu web. Mỗi yêu cầu chạy ở một luồng riêng, còn kết
        nối SQLite chỉ dùng được trong luồng đã mở nó."""
        repository = RequestRepository(self.repository.path)
        try:
            yield repository
        finally:
            repository.close()

    def dashboard(self, credentials: DashboardCredentials | None) -> DashboardContext:
        """Những thứ `create_app` cần để phục vụ dashboard."""
        return DashboardContext(
            open_repository=self.dashboard_repository,
            config=self.config,
            calendar=self.calendar,
            clock=self.clock,
            locales=load_locales(),
            reports_dir=self.reports_dir,
            current_version=self.model_spec_version,
            credentials=credentials,
        )

    def _version_of(self, config: AppConfig) -> ConfigVersion:
        return ConfigVersion(
            config_version=config_version(config, self.files),
            model_spec_version=model_spec_version(config, self.component_versions(config)),
            snapshot=snapshot(config, self.files),
            first_seen_at=self.clock.now(),
        )


@contextmanager
def open_app(
    config_path: Path | None, *, base_dir: Path = Path("."), read_only: bool = False
) -> Iterator[AppContext]:
    """Nạp cấu hình và mở mọi thứ cần thiết; đóng lại khi ra khỏi khối lệnh.

    Đường dẫn tương đối trong cấu hình được hiểu theo `base_dir`, thư mục gốc của dự án.

    `read_only` dành cho dashboard: kho từ chối mọi lệnh ghi, và log nằm ở thư mục con `web` vì hai
    tiến trình không được xoay vòng cùng một file log.
    """
    config = load_config(config_path, base_dir=base_dir)
    log_dir = base_dir / config.logging.dir
    if read_only:
        log_dir /= "web"
    config = config.model_copy(
        update={"logging": config.logging.model_copy(update={"dir": log_dir})}
    )
    close_logging = setup_logging(config.logging, timezone=config.market_rules.timezone)
    repository = SqliteRepository(base_dir / config.storage.db_path, read_only=read_only)
    try:
        load_plugins(base_dir / PLUGINS_DIR)
        check_plugins(config)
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
