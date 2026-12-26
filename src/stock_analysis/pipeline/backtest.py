"""Một lần backtest trọn vẹn (`sa backtest`).

Thứ tự quan trọng: mọi lý do từ chối được xét **trước khi** ghi gì; lần mở cửa sổ khóa được ghi
**trước khi** đọc giá; dữ liệu bị cắt tại ngày cuối của cửa sổ cuối cùng **trước khi** vào
engine (`contracts/cli.md`, `contracts/backtest-report.md`).
"""

import json
import logging
import uuid
from collections.abc import Callable, Mapping, Sequence
from dataclasses import asdict, dataclass, replace
from datetime import date, time
from functools import partial
from importlib import metadata
from pathlib import Path
from typing import Any

import pandas as pd
import yaml

from stock_analysis.backtest.comparison import compare, threshold_for, with_brier
from stock_analysis.backtest.engine import (
    EngineResult,
    engine_settings,
    resolve_workers,
    run_engine,
    with_extra,
)
from stock_analysis.backtest.evaluate import evaluate
from stock_analysis.backtest.holdout import (
    SymbolData,
    cut_data,
    cut_table,
    next_locked_window,
    open_holdout,
)
from stock_analysis.backtest.sensitivity import (
    METRICS,
    Grid,
    grid_specs,
    parse_grid,
    split_windows,
)
from stock_analysis.backtest.verdict import next_step
from stock_analysis.backtest.windows import EvaluationWindow, evaluation_windows, select_windows
from stock_analysis.config.schema import AppConfig
from stock_analysis.config.version import SECRET_KEY
from stock_analysis.core import run_context
from stock_analysis.core.calendar import TradingCalendar
from stock_analysis.core.errors import ConfigError, StockAnalysisError
from stock_analysis.core.extra_data import ExtraData
from stock_analysis.core.fingerprint import data_fingerprint
from stock_analysis.core.forecasting import ForecastModel, extras_aggregator
from stock_analysis.core.models import (
    EXPLORATION,
    BacktestRun,
    BacktestStatus,
    ConfigVersion,
    Experiment,
    Instrument,
)
from stock_analysis.core.ports import (
    ArtifactStore,
    BacktestRepository,
    Clock,
    CorporateActionSource,
)
from stock_analysis.core.quality.eligibility import StepRun, freshness_skip_reasons
from stock_analysis.pipeline.actions import current_actions_hashes
from stock_analysis.pipeline.backtest_extras import (
    AGGREGATORS_REPORT_NAME,
    COMPARED_AGGREGATORS,
    GRID_REPORT_NAME,
    LEARNING_REPORT_NAME,
    REPORT_NAME,
    AblationArtifacts,
    GridArtifacts,
    LearningArtifacts,
    compare_aggregators,
    conclusion,
    current_params,
    enabled_ids,
    learned_table,
    locked_spans,
    run_ablation,
    run_grid,
    run_learning,
    structure_specs,
)
from stock_analysis.pipeline.experiments import (
    ThresholdDiff,
    compare_thresholds,
    latest_registered,
    lock_experiment,
    require_experiment,
    require_same_structure,
    thresholds_snapshot,
)
from stock_analysis.pipeline.extra_data import load_extra
from stock_analysis.pipeline.scorecard import LEARNED_KEY
from stock_analysis.reporting import disclaimer
from stock_analysis.reporting.aggregator_report import render_aggregator_report
from stock_analysis.reporting.backtest_report import ReportData, SymbolFacts, render_report
from stock_analysis.reporting.backtest_warnings import WarningFacts, backtest_warnings
from stock_analysis.reporting.figures import backtest_figures

logger = logging.getLogger(__name__)

_STEP = "backtest"
_LOADING_STEPS = ("ingest", "reprocess")
_LIBRARIES = ("pandas", "numpy", "pyarrow", "pydantic", "TA-Lib", "matplotlib")
_MISSING_DATA = (
    "Chỉ số VN30 chưa có trong dữ liệu; phương pháp và báo cáo chỉ dùng VNINDEX.",
    "Chưa có dữ liệu khối ngoại, cơ bản và tin tức; Phase 1 chỉ dùng giá và khối lượng.",
)


@dataclass(frozen=True)
class BacktestSetup:
    """Mô hình và phiên bản đã ghép sẵn, do `cli/composition.py` dựng.

    `model_factory` phải gửi được sang tiến trình khác.
    """

    config: AppConfig
    version: ConfigVersion
    model_factory: Callable[[], ForecastModel]
    code_commit: str
    code_dirty: bool
    index_code: str
    # `model_spec_version` của cấu trúc chỉ bật các phương pháp được chọn (để đếm biến thể).
    variant_spec: Callable[..., str] | None = None
    # Mô hình chỉ có một phương pháp với tham số của một điểm lưới.
    grid_factory: Callable[[str, dict[str, Any]], Callable[[], ForecastModel]] | None = None
    # Champion hiện tại, có khi đo một ứng viên từ file phủ (`--overlay`).
    champion: "BacktestSetup | None" = None
    # Các cách tổng hợp khác để so chung: id → (phiên bản cấu trúc, mô hình).
    rivals: Callable[[], dict[str, tuple[str, ForecastModel]]] | None = None


@dataclass(frozen=True)
class BacktestRequest:
    """Yêu cầu chạy backtest: thí nghiệm, khoảng ngày và có mở cửa sổ khóa hay không.

    `ablation` bật phép đo bỏ-từng-phương-pháp. `analyzers` là các phương pháp được chọn để đo;
    nơi gọi đã dựng `BacktestSetup` theo đúng các phương pháp đó (`backtest_setup(analyzers)`).
    """

    experiment_id: str = EXPLORATION
    start: date | None = None
    end: date | None = None
    open_holdout: bool = False
    ablation: bool = False
    analyzers: tuple[str, ...] | None = None
    # Lưới độ nhạy đọc từ file (`sa sensitivity`), chưa kiểm; `metric` chọn điểm tốt nhất.
    grid: Any = None
    metric: str = "balanced_accuracy"


@dataclass(frozen=True)
class BacktestOutcome:
    """`missing` là mã bị bỏ qua hoặc lỗi, kèm lý do. Lần `failed` không có báo cáo."""

    run: BacktestRun
    metrics: dict[str, Any]
    report: str
    missing: dict[str, str]
    holdout_remaining: int


Confirm = Callable[[EvaluationWindow, int], bool]


# ------------------------------------------------------------------ ngưỡng và cửa sổ


def _threshold_difference(
    repository: BacktestRepository, experiment: Experiment, config: AppConfig
) -> ThresholdDiff:
    """So ngưỡng đang dùng với bản đã đăng ký (FR-036). Bị từ chối thì báo `ConfigError`."""
    latest = latest_registered(repository)
    if latest is None:
        raise ConfigError(
            "Chưa có thí nghiệm nào đăng ký ngưỡng. Hãy đăng ký trước khi xem kết quả: "
            "`sa experiment new --id <tên> --hypothesis <giả thuyết> --criteria <tiêu chí>`"
        )
    reference = latest if experiment.experiment_id == EXPLORATION else experiment
    difference = compare_thresholds(
        thresholds_snapshot(config), reference.registered_thresholds or {}
    )
    if difference.keys and experiment.experiment_id != EXPLORATION:
        keys = ", ".join(difference.keys)
        raise ConfigError(
            f"Ngưỡng đang dùng khác bản đã đăng ký của “{experiment.experiment_id}” ở: {keys}. "
            "Hãy trả lại ngưỡng cũ, hoặc đăng ký thí nghiệm mới bằng `sa experiment new`."
        )
    return difference


def _check_request(experiment: Experiment, request: BacktestRequest) -> None:
    if request.analyzers is not None and not request.ablation and request.grid is None:
        raise ConfigError("--analyzers chỉ dùng cùng --ablation")
    if request.grid is not None:
        if experiment.experiment_id == EXPLORATION:
            raise ConfigError(
                f"Độ nhạy cần một thí nghiệm đã đăng ký, không dùng với `{EXPLORATION}`"
            )
        if request.open_holdout or request.ablation:
            raise ConfigError("Độ nhạy không dùng cùng --open-holdout hay --ablation")
        if request.metric not in METRICS:
            raise ConfigError(f"--metric phải là một trong: {', '.join(METRICS)}")
    if request.ablation:
        if experiment.experiment_id == EXPLORATION:
            raise ConfigError(
                f"--ablation cần một thí nghiệm đã đăng ký, không dùng với `{EXPLORATION}`"
            )
        if request.open_holdout:
            raise ConfigError("--ablation không dùng cùng --open-holdout")
    if not request.open_holdout:
        return
    if experiment.experiment_id == EXPLORATION:
        raise ConfigError(
            f"--open-holdout cần một thí nghiệm đã đăng ký, không dùng với `{EXPLORATION}`"
        )
    if request.start is not None or request.end is not None:
        raise ConfigError("--open-holdout không dùng cùng --from, --to")
    if experiment.status == "closed":
        raise ConfigError(f"Thí nghiệm “{experiment.experiment_id}” đã đóng; hãy đăng ký mới")


def _check_champion(setup: BacktestSetup, experiment: Experiment, request: BacktestRequest) -> None:
    """Điều kiện riêng của `--overlay`: so ứng viên với champion trên vùng phát triển."""
    if setup.champion is None:
        return
    if experiment.experiment_id == EXPLORATION:
        raise ConfigError(
            f"--overlay cần một thí nghiệm đã đăng ký, không dùng với `{EXPLORATION}`"
        )
    if request.open_holdout or request.ablation or request.analyzers is not None:
        raise ConfigError("--overlay không dùng cùng --open-holdout, --ablation hay --analyzers")
    if setup.champion.version.model_spec_version == setup.version.model_spec_version:
        raise ConfigError("File phủ cho ra đúng cấu trúc của champion hiện tại, không có gì để so")


def _check_learning(setup: BacktestSetup, where: str) -> bool:
    """Cách tổng hợp có phải học mới dùng được không; phải học mà đang tắt tự học thì từ chối."""
    if extras_aggregator(setup.model_factory().aggregator) is None:
        return False
    if not setup.config.learning.enabled:
        raise ConfigError(
            f"Cách tổng hợp “{setup.config.aggregator.id}” phải học mới dùng được: hãy đặt "
            f"`learning.enabled: true` trong {where}"
        )
    return True


def _comparison(
    champion: BacktestSetup,
    config: AppConfig,
    champion_forecasts: pd.DataFrame,
    forecasts: pd.DataFrame,
    *,
    n_variants_total: int,
) -> dict[str, Any]:
    """Số so cặp với champion, đủ để cổng promotion xét điều kiện backtest."""
    horizons, bootstrap = config.labels.horizons, config.backtest.bootstrap
    alpha = config.significance.alpha
    threshold = threshold_for(alpha, variants=n_variants_total, horizons=len(horizons))
    found = compare(
        with_brier(champion_forecasts),
        with_brier(forecasts),
        horizons=horizons,
        threshold=threshold,
        samples=bootstrap.samples,
        seed=config.backtest.seed,
        confidence=bootstrap.confidence,
        block_multiple=bootstrap.block_multiple,
    )
    return {
        "champion_spec": champion.version.model_spec_version,
        "n_variants_total": n_variants_total,
        "alpha": alpha,
        "threshold": threshold,
        "margin": config.champion_challenger.non_inferiority_margin,
        # Qua JSON một lượt để bản trong bộ nhớ giống hệt bản đọc lại từ kho.
        "horizons": json.loads(json.dumps({name: asdict(item) for name, item in found.items()})),
    }


def _select(
    windows: Sequence[EvaluationWindow],
    experiment: Experiment,
    request: BacktestRequest,
    opened_here: set[str],
) -> list[EvaluationWindow]:
    """Cửa sổ của lần chạy không mở holdout."""
    if experiment.experiment_id == EXPLORATION:
        return select_windows(windows, start=request.start, end=request.end)
    region = set(experiment.data_region)
    if request.start is None and request.end is None:
        return [w for w in windows if w.window_id in region]
    chosen = select_windows(windows, start=request.start, end=request.end)
    outside = [w.window_id for w in chosen if w.window_id not in region | opened_here]
    if outside:
        raise ConfigError(
            f"Cửa sổ {', '.join(outside)} nằm ngoài vùng dữ liệu đã đăng ký của "
            f"“{experiment.experiment_id}”; hãy đăng ký thí nghiệm mới bằng `sa experiment new`"
        )
    return chosen


def _replay_range(
    windows: Sequence[EvaluationWindow], chosen: Sequence[EvaluationWindow]
) -> tuple[str, str] | None:
    """`--from`, `--to` của lệnh chạy lại; trống khi các cửa sổ đã chạy không liền nhau."""
    first, last = chosen[0], chosen[-1]
    between = [w for w in windows if first.start <= w.start <= last.start]
    if len(between) != len(chosen):
        return None
    return first.start.isoformat(), last.end.isoformat()


# ------------------------------------------------------------------ dữ liệu


def _freshness(repository: BacktestRepository, symbol: str, actions_hash: str) -> tuple[str, ...]:
    """Lý do bỏ qua mã vì chưa chạy lại kiểm tra; không đọc giá."""
    loads = [
        run.finished_at
        for step in _LOADING_STEPS
        for run in repository.list_runs(step=step, symbol=symbol, status="ok")
        if run.finished_at is not None
    ]
    checks = []
    for step in ("quality", "adjust"):
        runs = repository.list_runs(step=step, symbol=symbol, status="ok")
        checks.append(StepRun(runs[-1].started_at, runs[-1].actions_hash) if runs else None)
    return freshness_skip_reasons(
        last_ingest=max(loads, default=None),
        last_quality=checks[0],
        last_adjust=checks[1],
        actions_hash=actions_hash,
    )


def _grid_with_extra(
    factory: Callable[[str, dict[str, Any]], Callable[[], ForecastModel]],
    extra: Mapping[str, ExtraData],
    analyzer: str,
    point: dict[str, Any],
) -> Callable[[], ForecastModel]:
    return with_extra(factory(analyzer, point), extra)


def _supplied(setup: BacktestSetup, extra: Mapping[str, ExtraData]) -> BacktestSetup:
    """Đưa dữ liệu bổ sung vào mọi mô hình của lần chạy, gồm cả champion và các điểm lưới."""
    return replace(
        setup,
        model_factory=with_extra(setup.model_factory, extra),
        grid_factory=(
            None
            if setup.grid_factory is None
            else partial(_grid_with_extra, setup.grid_factory, extra)
        ),
        champion=None if setup.champion is None else _supplied(setup.champion, extra),
    )


def _merged(parts: Sequence[ExtraData]) -> ExtraData:
    return ExtraData(
        flows=tuple(item for part in parts for item in part.flows),
        breadth=tuple(item for part in parts for item in part.breadth),
        reports=tuple(item for part in parts for item in part.reports),
    )


def _symbol_facts(
    data: SymbolData,
    *,
    repository: BacktestRepository,
    calendar: TradingCalendar,
    history_start: date,
    cutoff: date,
) -> SymbolFacts:
    """Số liệu cho mục “Dữ liệu” của báo cáo, tính đến ngày cắt."""
    symbol = data.instrument.symbol
    bars = data.bars[data.bars["date"] >= pd.Timestamp(history_start)]
    days = set(bars["date"].dt.date)
    first, last = (min(days), max(days)) if days else (None, None)
    missing = 0
    if first is not None and last is not None:
        expected = calendar.trading_days(
            max(first, calendar.valid_from), min(cutoff, calendar.valid_through)
        )
        missing = sum(1 for day in expected if day not in days)
    events = {a.ex_date for a in data.actions if history_start <= a.ex_date <= cutoff}
    unverified = {a.ex_date for a in data.actions if not a.verified} & events
    mismatches = [
        m for m in repository.load_mismatches(symbol) if history_start <= m.change_date <= cutoff
    ]
    return SymbolFacts(
        symbol=symbol,
        first_date=None if first is None else first.isoformat(),
        last_date=None if last is None else last.isoformat(),
        missing_sessions=missing,
        derived_sessions=int(bars["derived"].astype(bool).sum()) if len(bars) else 0,
        mismatches=len(mismatches),
        verified_events=len(events - unverified),
        unverified_events=len(unverified),
    )


# ------------------------------------------------------------------ kết quả


def _plain(value: Any) -> Any:
    """Đổi cấu hình thành kiểu YAML an toàn; giữ ngày là ngày để nạp lại được."""
    if isinstance(value, dict):
        return {key: _plain(item) for key, item in value.items() if not SECRET_KEY.search(str(key))}
    if isinstance(value, list | tuple):
        return [_plain(item) for item in value]
    if isinstance(value, Path):
        return value.as_posix()
    if isinstance(value, time):
        return value.strftime("%H:%M")
    return value


def config_yaml(config: AppConfig) -> str:
    """Cấu hình đã hợp nhất, bỏ bí mật, để chạy lại bằng `--config`."""
    text: str = yaml.safe_dump(
        _plain(config.model_dump(mode="python")), allow_unicode=True, sort_keys=False
    )
    return text


def _libraries() -> dict[str, str]:
    found = {}
    for name in _LIBRARIES:
        try:
            found[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            continue
    return found


def _missing_symbols(
    skipped: dict[str, str], result: EngineResult, wanted: Sequence[str]
) -> dict[str, str]:
    """Mã bị bỏ qua, lỗi, hoặc không có dự báo nào."""
    missing = dict(skipped)
    for outcome in result.outcomes:
        if outcome.error is not None:
            missing[outcome.symbol] = outcome.error
        elif not outcome.forecasts:
            missing[outcome.symbol] = outcome.skip_reason or "Không có dự báo nào"
    found = {outcome.symbol for outcome in result.outcomes}
    for symbol in wanted:
        if symbol not in found:
            missing.setdefault(symbol, "Không có dự báo nào")
    return missing


def _point_spec(
    variant_spec: Callable[..., str], analyzers: list[str], analyzer: str, point: dict[str, Any]
) -> str:
    return variant_spec(analyzers, (analyzer, point))


def _summary(metrics: dict[str, Any], windows: Sequence[EvaluationWindow]) -> str:
    """Một dòng kết quả ghi vào thí nghiệm."""
    verdicts = ", ".join(
        f"{name}: {result['verdict']}" for name, result in metrics["horizons"].items()
    )
    step = metrics["next_step"] or "chưa có bước tiếp theo"
    span = f"{windows[0].window_id}–{windows[-1].window_id}"
    text = f"{span}; {verdicts}; {step}; result_hash {metrics['result_hash'][:12]}"
    if "ablation" in metrics:
        text += f"; {conclusion(metrics['ablation'])}"
    return text


def run_backtest(
    setup: BacktestSetup,
    *,
    repository: BacktestRepository,
    artifacts: ArtifactStore,
    calendar: TradingCalendar,
    clock: Clock,
    manual: CorporateActionSource,
    request: BacktestRequest,
    confirm: Confirm | None = None,
    run_id: str | None = None,
) -> BacktestOutcome:
    """Chạy, ghi báo cáo và lưu lần chạy.

    Yêu cầu bị từ chối là `ConfigError` và không để lại dấu vết. `confirm` được gọi trước khi
    mở cửa sổ khóa; không có `confirm` nghĩa là người gọi đã đồng ý.
    """
    config = setup.config
    run_id = run_id or run_context.current().run_id or str(uuid.uuid4())
    experiment = require_experiment(repository, request.experiment_id)
    _check_request(experiment, request)
    _check_champion(setup, experiment, request)
    needs_learning = _check_learning(setup, "file phủ")
    champion_learns = setup.champion is not None and _check_learning(
        setup.champion, "cấu hình của champion"
    )
    difference = _threshold_difference(repository, experiment, config)
    require_same_structure(experiment, setup.version.model_spec_version)

    usage = repository.list_holdout_usage()
    windows = evaluation_windows(
        config.backtest.test_windows,
        calendar=calendar,
        opened=[item.window_id for item in usage],
    )
    if request.open_holdout:
        chosen = [next_locked_window(windows)]
    else:
        opened_here = {
            item.window_id for item in usage if item.experiment_id == experiment.experiment_id
        }
        chosen = _select(windows, experiment, request, opened_here)
    if not chosen:
        raise ConfigError("Không có cửa sổ kiểm tra nào để chạy")
    grid: Grid | None = None
    if request.grid is not None:
        model = setup.model_factory()
        grid = parse_grid(request.grid, analyzers=current_params(config, model))
        split_windows([w.window_id for w in chosen], config.sensitivity.oos_windows)

    raw_files = repository.load_raw_files()
    if not raw_files:
        raise StockAnalysisError("Chưa có file gốc nào, hãy chạy `sa ingest`", step=_STEP)
    instruments = [Instrument.model_validate(i.model_dump()) for i in config.universe.symbols]
    symbols = [item.symbol for item in instruments]
    hashes = current_actions_hashes(manual, config, symbols)
    skipped = {
        symbol: "; ".join(reasons)
        for symbol in symbols
        if (reasons := _freshness(repository, symbol, hashes[symbol]))
    }
    eligible = [item for item in instruments if item.symbol not in skipped]
    if not eligible:
        details = "; ".join(f"{symbol}: {why}" for symbol, why in skipped.items())
        raise StockAnalysisError(f"Mọi mã đều bị bỏ qua. {details}", step=_STEP)

    remaining = sum(1 for window in windows if window.status == "locked")
    if request.open_holdout:
        [window] = chosen
        latest_data = max(file.file_date for file in raw_files)
        if latest_data < window.start:
            raise ConfigError(
                f"Cửa sổ {window.window_id} bắt đầu {window.start} nhưng chưa có dữ liệu "
                f"(mới đến {latest_data}); mở lúc này sẽ phí mất cửa sổ"
            )
        if confirm is not None and not confirm(window, remaining):
            raise ConfigError(
                f"Chưa mở cửa sổ {window.window_id}. Chạy lại và đồng ý, hoặc thêm --yes"
            )
    # Lần mở cửa sổ và lần chạy đều tham chiếu phiên bản cấu hình.
    repository.save_config_version(setup.version)
    repository.save_instruments(instruments)
    if request.open_holdout:
        opened, remaining = open_holdout(
            windows,
            repository=repository,
            experiment_id=experiment.experiment_id,
            run_id=run_id,
            config_version=setup.version.config_version,
            now=clock.now(),
        )
        chosen = [opened]

    # Từ đây mới đọc giá, và chỉ đến ngày cắt.
    cutoff = max(window.end for window in chosen)
    data = [
        cut_data(
            SymbolData(
                instrument=instrument,
                bars=repository.load_bars(instrument.symbol),
                actions=tuple(repository.load_actions(instrument.symbol)),
            ),
            cutoff,
        )
        for instrument in eligible
    ]
    index_bars = cut_table(repository.load_index_bars(setup.index_code), cutoff)
    needs_extra = setup.model_factory().needs_extra_data
    if needs_extra or (
        setup.champion is not None and setup.champion.model_factory().needs_extra_data
    ):
        extra = load_extra(repository, [item.instrument.symbol for item in data], cutoff)
        setup = _supplied(setup, extra)
    history_start = config.analysis.history_start
    data_hash = data_fingerprint(
        bars=pd.concat(
            [item.bars.assign(symbol=item.instrument.symbol) for item in data], ignore_index=True
        ),
        actions=[action for item in data for action in item.actions],
        index_bars=index_bars,
        history_start=history_start,
        as_of=cutoff,
        # Độ rộng thị trường lặp lại ở mỗi mã; không sao vì đây chỉ là đầu vào của phép băm.
        extra=_merged(list(extra.values())) if needs_extra else None,
    )
    data_until = None if index_bars.empty else index_bars["date"].max().date()
    lengths = {
        w.window_id: w.actual_sessions
        for w in evaluation_windows(
            config.backtest.test_windows, calendar=calendar, data_until=data_until
        )
    }
    chosen = [
        EvaluationWindow(w.window_id, w.start, w.end, lengths[w.window_id], w.status)
        for w in chosen
    ]

    # Cửa sổ vừa mở ở lần chạy này không còn khóa.
    locked = [span for span in locked_spans(windows) if span[0] not in {w.start for w in chosen}]
    settings = engine_settings(config, chosen, locked=locked)
    workers = resolve_workers(config.backtest.workers, len(data))
    result = run_engine(
        setup.model_factory,
        data,
        index_bars=index_bars,
        calendar=calendar,
        settings=settings,
        workers=workers,
        record_signals=request.ablation or grid is not None or config.learning.enabled,
    )
    forecasts = result.forecasts.copy()
    forecasts.insert(0, "run_id", run_id)
    missing = _missing_symbols(skipped, result, symbols)

    horizons = evaluate(
        forecasts,
        horizons=config.labels.horizons,
        windows=chosen,
        bootstrap=config.backtest.bootstrap,
        seed=config.backtest.seed,
    )
    ran = {window.window_id for window in chosen}
    locked_from = config.backtest.test_windows.locked_from
    step, step_reason = next_step(
        {name: item["verdict"] for name, item in horizons.items()},
        missing_symbols=sorted(missing),
        missing_windows=[
            w.window_id for w in windows if w.start < locked_from and w.window_id not in ran
        ],
    )
    spec = setup.version.model_spec_version
    specs = [spec]
    if request.ablation:
        if setup.variant_spec is None:
            raise ConfigError("Thiếu cách tính phiên bản cấu trúc cho --ablation")
        specs = structure_specs(spec, enabled_ids(config), setup.variant_spec)
    if grid is not None:
        if setup.variant_spec is None or setup.grid_factory is None:
            raise ConfigError("Thiếu cách dựng mô hình cho lưới độ nhạy")
        specs = grid_specs(
            spec,
            grid,
            partial(_point_spec, setup.variant_spec, enabled_ids(config), grid.analyzer),
        )
    rivals: dict[str, tuple[str, ForecastModel]] = {}
    if needs_learning and grid is None and setup.rivals is not None:
        rivals = setup.rivals()
        specs = list(dict.fromkeys([*specs, *(name for name, _ in rivals.values())]))
    n_variants, n_total = repository.count_variants(experiment.experiment_id, adding=specs)
    facts = [
        _symbol_facts(
            item,
            repository=repository,
            calendar=calendar,
            history_start=history_start,
            cutoff=cutoff,
        )
        for item in data
    ]
    warnings = backtest_warnings(
        WarningFacts(
            symbols=tuple(symbols),
            sectors=tuple(item.sector for item in instruments),
            unverified_events=sum(item.unverified_events for item in facts),
            holdout_opened=len(repository.list_holdout_usage()),
            holdout_remaining=remaining,
            n_variants=n_variants,
            n_variants_total=n_total,
            difference=difference,
            missing=missing,
        )
    )
    metrics: dict[str, Any] = {
        "run_id": run_id,
        "result_hash": None,
        "data_hash": data_hash,
        "experiment_id": experiment.experiment_id,
        "n_variants": n_variants,
        "n_variants_total": n_total,
        "windows": [
            {
                "id": w.window_id,
                "start": w.start.isoformat(),
                "end": w.end.isoformat(),
                "actual_sessions": w.actual_sessions,
                "status": w.status,
            }
            for w in chosen
        ],
        "horizons": horizons,
        "next_step": step,
        "next_step_reason": step_reason,
        "warnings": warnings,
        "disclaimer": disclaimer.add_to_json({})["disclaimer"],
    }

    status: BacktestStatus = "partial" if missing else "ok"
    if forecasts.empty:
        status = "failed"
    ablation: AblationArtifacts | None = None
    if request.ablation and status != "failed" and result.signals is not None:
        ablation = run_ablation(
            config,
            setup.model_factory(),
            forecasts,
            result.signals,
            result.outcomes,
            run_id=run_id,
            experiment_id=experiment.experiment_id,
            symbols=len(data),
            n_variants=n_variants,
            n_variants_total=n_total,
            warnings=warnings,
        )
        # Hai khóa này nằm ngoài `_HASHED_KEYS` nên không đổi `result_hash`.
        metrics["ablation"] = ablation.metrics
        metrics["variant_specs"] = specs
        if ablation.patterns is not None:
            metrics["pattern_stats"] = ablation.patterns
    sensitivity: GridArtifacts | None = None
    if grid is not None and status != "failed" and result.signals is not None:
        assert setup.grid_factory is not None  # đã kiểm khi đếm biến thể
        sensitivity = run_grid(
            config,
            setup.model_factory(),
            grid,
            factory=setup.grid_factory,
            data=data,
            index_bars=index_bars,
            calendar=calendar,
            settings=settings,
            workers=workers,
            forecasts=forecasts,
            signals=result.signals,
            metric=request.metric,
            window_ids=[w.window_id for w in chosen],
            run_id=run_id,
            experiment_id=experiment.experiment_id,
            n_variants=n_variants,
            n_variants_total=n_total,
            warnings=warnings,
        )
        metrics["sensitivity"] = sensitivity.metrics
        metrics["variant_specs"] = specs
    learned: LearningArtifacts | None = None
    aggregators_report: str | None = None
    # Độ nhạy chạy lại riêng một phương pháp nhiều lần, nên không kèm phần tự học.
    if (
        config.learning.enabled
        and grid is None
        and status != "failed"
        and result.signals is not None
    ):
        learn_with = partial(
            run_learning,
            config,
            forecasts=forecasts,
            signals=result.signals,
            calendar=calendar,
            settings=settings,
            windows=windows,
            code_version=setup.code_commit,
            created_at=clock.now(),
            run_id=run_id,
            experiment_id=experiment.experiment_id,
            warnings=warnings,
            index_bars=index_bars,
            trained=result.trained,
        )
        learned = learn_with(setup.model_factory(), model_spec_version=spec)
        metrics["learning"] = learned.metrics  # cũng nằm ngoài `_HASHED_KEYS`
        if rivals:
            runs = {config.aggregator.id: (spec, learned.forecasts)} | {
                name: (other, learn_with(model, model_spec_version=other).forecasts)
                for name, (other, model) in rivals.items()
            }
            found = compare_aggregators(
                config,
                {name: runs[name] for name in COMPARED_AGGREGATORS},
                n_variants_total=n_total,
            )
            metrics["aggregators"] = found
            metrics["variant_specs"] = specs
            aggregators_report = render_aggregator_report(
                found, run_id=run_id, experiment_id=experiment.experiment_id, warnings=warnings
            )
    if setup.champion is not None and status != "failed":
        # Cùng dữ liệu đã cắt, cùng cửa sổ và nhãn; file phủ không đổi được các phần đó.
        champion_settings = engine_settings(setup.champion.config, chosen, locked=locked)
        beside = run_engine(
            setup.champion.model_factory,
            data,
            index_bars=index_bars,
            calendar=calendar,
            settings=champion_settings,
            workers=workers,
            record_signals=champion_learns,
        )
        champion_forecasts = beside.forecasts
        if champion_learns and beside.signals is not None:
            champion_forecasts = run_learning(
                setup.champion.config,
                setup.champion.model_factory(),
                beside.forecasts,
                beside.signals,
                calendar=calendar,
                settings=champion_settings,
                windows=windows,
                model_spec_version=setup.champion.version.model_spec_version,
                code_version=setup.code_commit,
                created_at=clock.now(),
                run_id=run_id,
                experiment_id=experiment.experiment_id,
                warnings=warnings,
                index_bars=index_bars,
                trained=beside.trained,
            ).forecasts
        # Nằm ngoài `_HASHED_KEYS` nên không đổi `result_hash`.
        # Engine chưa có tham số học, nên cách tổng hợp phải học được đo bằng dự báo đã học tuần
        # tự, ở cả hai phía; nếu không thì số đo là của bỏ phiếu.
        measured = learned.forecasts if needs_learning and learned is not None else forecasts
        metrics["comparison"] = _comparison(
            setup.champion, config, champion_forecasts, measured, n_variants_total=n_total
        )
    if needs_learning:
        # Lần chạy không kèm phần tự học (ví dụ độ nhạy) thì không làm tham chiếu giám sát được.
        metrics[LEARNED_KEY] = learned is not None
    raw_files_until = max(pd.Timestamp(file.fetched_at) for file in raw_files).to_pydatetime()
    report, artifacts_path = "", None
    if status != "failed":
        metrics["result_hash"] = artifacts.result_hash(forecasts, metrics)
        figures = backtest_figures(horizons)
        extra_reports: dict[str, str] = {}
        if ablation is not None:
            figures |= ablation.figures
            extra_reports[REPORT_NAME] = ablation.report
        if sensitivity is not None:
            figures |= sensitivity.figures
            extra_reports[GRID_REPORT_NAME] = sensitivity.report
        if learned is not None:
            extra_reports[LEARNING_REPORT_NAME] = learned.report
        if aggregators_report is not None:
            extra_reports[AGGREGATORS_REPORT_NAME] = aggregators_report
        report = render_report(
            ReportData(
                run_id=run_id,
                experiment_id=experiment.experiment_id,
                created_at=clock.now(),
                windows=tuple(chosen),
                horizons=horizons,
                next_step=step,
                next_step_reason=step_reason,
                holdout=request.open_holdout,
                symbols=tuple(facts),
                missing_data=_MISSING_DATA,
                warnings=warnings,
                config_version=setup.version.config_version,
                model_spec_version=spec,
                data_hash=data_hash,
                raw_files_until=raw_files_until.isoformat(),
                code_commit=setup.code_commit,
                code_dirty=setup.code_dirty,
                seed=config.backtest.seed,
                libraries=_libraries(),
                directory=artifacts.backtest_dir(run_id).as_posix(),
                replay_range=_replay_range(windows, chosen),
                result_hash=metrics["result_hash"],
                figures={name.removesuffix(".png"): f"figures/{name}" for name in figures},
                horizon_sessions=config.labels.horizons,
            )
        )
        artifacts_path = artifacts.save_backtest(
            run_id,
            forecasts=forecasts,
            metrics=metrics,
            config_yaml=config_yaml(config),
            report=report,
            figures=figures,
            signals=result.signals if extra_reports else None,
            extra_reports=extra_reports,
            learned_forecasts=(
                learned_table(learned.forecasts, forecasts)
                if needs_learning and learned is not None
                else None
            ),
        )

    run = BacktestRun(
        run_id=run_id,
        experiment_id=experiment.experiment_id,
        config_version=setup.version.config_version,
        model_spec_version=spec,
        code_version=setup.code_commit + ("-dirty" if setup.code_dirty else ""),
        seed=config.backtest.seed,
        data_hash=data_hash,
        raw_files_until=raw_files_until,
        period=f"{chosen[0].start.isoformat()}..{chosen[-1].end.isoformat()}",
        windows=tuple(w.window_id for w in chosen),
        status=status,
        result_hash=metrics["result_hash"],
        metrics=metrics,
        artifacts_path=artifacts_path,
        created_at=clock.now(),
    )
    repository.save_backtest_run(run)
    if status != "failed":
        lock_experiment(repository, experiment.experiment_id, result=_summary(metrics, chosen))
    logger.info("backtest xong", extra={"event": "backtest_done", "status": status})
    return BacktestOutcome(run, metrics, report, missing, remaining)
