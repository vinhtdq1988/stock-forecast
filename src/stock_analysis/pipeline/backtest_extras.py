"""Phần việc sau engine của `sa backtest --ablation` (FR-027, FR-030).

Tách khỏi `backtest.py` để file đó không phình thêm. Engine đã ghi tín hiệu một lần; ở đây chỉ gộp
lại từng biến thể, kiểm định và đóng gói kết quả. Không đọc kho, không ghi file.
"""

import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any

import pandas as pd

from stock_analysis.backtest.ablation import contributions, recombine, replay_signals
from stock_analysis.backtest.engine import EngineSettings, SymbolOutcome, run_signals
from stock_analysis.backtest.holdout import SymbolData
from stock_analysis.backtest.pattern_stats import pattern_stats, pending_tests
from stock_analysis.backtest.sensitivity import (
    Grid,
    evaluate_grid,
    grid_points,
    split_windows,
)
from stock_analysis.backtest.walk_forward_learning import learn_walk_forward, learning_metrics
from stock_analysis.backtest.windows import EvaluationWindow
from stock_analysis.config.schema import AppConfig
from stock_analysis.core.calendar import TradingCalendar
from stock_analysis.core.errors import StockAnalysisError
from stock_analysis.core.forecasting import ForecastModel
from stock_analysis.reporting.ablation_report import render_ablation_report
from stock_analysis.reporting.figures import ablation_figures, sensitivity_figures
from stock_analysis.reporting.learning_report import render_learning_report
from stock_analysis.reporting.sensitivity_report import render_sensitivity_report

NO_SIGNALS = "không có tín hiệu nào"
REPORT_NAME = "ablation.md"
GRID_REPORT_NAME = "sensitivity.md"
LEARNING_REPORT_NAME = "learning_report.md"
PATTERNS_ID = "patterns"


@dataclass(frozen=True)
class AblationArtifacts:
    """Kết quả ablation đã đóng gói: số liệu, báo cáo `ablation.md` và hình kèm theo."""

    metrics: dict[str, Any]
    report: str
    figures: dict[str, bytes]
    # Chỉ có khi cấu trúc đang đo có phương pháp mô hình nến.
    patterns: dict[str, Any] | None = None


def enabled_ids(config: AppConfig) -> list[str]:
    """Mã các phương pháp đang bật, theo thứ tự cấu hình."""
    return [item.id for item in config.analyzers if item.enabled]


def structure_specs(
    full_spec: str, analyzers: Sequence[str], variant_spec: Callable[[Sequence[str]], str]
) -> list[str]:
    """`model_spec_version` của đủ bộ và của từng biến thể bỏ một phương pháp, không trùng.

    Đây là các biến thể mà ablation đo; chúng được đếm vào `n_variants` (FR-030).
    """
    found = [full_spec]
    found += [variant_spec([other for other in analyzers if other != name]) for name in analyzers]
    return list(dict.fromkeys(found))


def failed_analyzers(
    analyzers: Sequence[str], signals: pd.DataFrame, outcomes: Sequence[SymbolOutcome]
) -> dict[str, str]:
    """Phương pháp không ghi được tín hiệu nào (lỗi mọi phiên), kèm lý do đầu tiên tìm thấy."""
    seen = set(signals["analyzer_id"])
    errors = [outcome.error for outcome in outcomes if outcome.error]
    found: dict[str, str] = {}
    for name in analyzers:
        if name in seen:
            continue
        reason = NO_SIGNALS
        for error in errors:
            match = re.search(rf"phương pháp {re.escape(name)} lỗi[^;]*", error)
            if match:
                reason = match.group(0)
                break
        found[name] = reason
    return found


def run_ablation(
    config: AppConfig,
    model: ForecastModel,
    forecasts: pd.DataFrame,
    signals: pd.DataFrame,
    outcomes: Sequence[SymbolOutcome],
    *,
    run_id: str,
    experiment_id: str,
    symbols: int,
    n_variants: int,
    n_variants_total: int,
    warnings: Sequence[str],
) -> AblationArtifacts:
    """Đo đóng góp của từng phương pháp rồi dựng `ablation.md` và hình tương quan.

    `model` chỉ dùng để lấy bộ tổng hợp và trọng số thật; `warnings` là khối cảnh báo bắt buộc.
    """
    skipped = failed_analyzers(enabled_ids(config), signals, outcomes)
    patterns = None
    if PATTERNS_ID in enabled_ids(config):
        directions: dict[str, int] = {}
        for analyzer in model.analyzers:
            directions |= getattr(analyzer, "REASON_CODES", {})
        patterns = pattern_stats(
            signals,
            directions=directions,
            horizon_sessions=config.labels.horizons,
            bootstrap=config.backtest.bootstrap,
            significance=config.significance,
            seed=config.backtest.seed,
        )
    found = contributions(
        forecasts,
        signals,
        aggregator=model.aggregator,
        weights=model.weights,
        settings=model.settings,
        horizon_sessions=config.labels.horizons,
        bootstrap=config.backtest.bootstrap,
        significance=config.significance,
        seed=config.backtest.seed,
        skipped=skipped,
        extra_tests=[] if patterns is None else pending_tests(patterns),
    )
    report = render_ablation_report(
        found,
        run_id=run_id,
        experiment_id=experiment_id,
        symbols=symbols,
        n_variants=n_variants,
        n_variants_total=n_variants_total,
        warnings=warnings,
        pattern_stats=patterns,
    )
    return AblationArtifacts(found, report, ablation_figures(found), patterns)


@dataclass(frozen=True)
class GridArtifacts:
    """Kết quả lưới độ nhạy đã đóng gói."""

    metrics: dict[str, Any]
    report: str
    figures: dict[str, bytes]


def current_params(config: AppConfig, model: ForecastModel) -> dict[str, Any]:
    """(`Params`, tham số đang dùng) của từng phương pháp đang bật, để kiểm lưới."""
    given = {item.id: item.params for item in config.analyzers}
    found: dict[str, Any] = {}
    for analyzer in model.analyzers:
        params_type = type(analyzer).Params
        current = params_type.model_validate(given[analyzer.id]).model_dump(mode="json")
        found[analyzer.id] = (params_type, current)
    return found


def run_grid(
    config: AppConfig,
    model: ForecastModel,
    grid: Grid,
    *,
    factory: Callable[[str, dict[str, Any]], Callable[[], ForecastModel]],
    data: Sequence[SymbolData],
    index_bars: pd.DataFrame,
    calendar: TradingCalendar,
    settings: EngineSettings,
    workers: int,
    forecasts: pd.DataFrame,
    signals: pd.DataFrame,
    metric: str,
    window_ids: Sequence[str],
    run_id: str,
    experiment_id: str,
    n_variants: int,
    n_variants_total: int,
    warnings: Sequence[str],
) -> GridArtifacts:
    """Chạy lại riêng phương pháp bị đổi cho từng điểm rồi gộp với tín hiệu đã ghi của phần còn lại.

    Lỗi của phương pháp ở một điểm là lỗi của cả lần chạy, để không so các điểm thiếu dữ liệu.
    """
    inside, outside = split_windows(window_ids, config.sensitivity.oos_windows)
    others = signals[signals["analyzer_id"] != grid.analyzer]
    measured = []
    for point in grid_points(grid):
        found = run_signals(
            factory(grid.analyzer, point),
            data,
            index_bars=index_bars,
            calendar=calendar,
            settings=settings,
            workers=workers,
        )
        errors = [o.error for o in found.outcomes if o.error]
        if errors:
            raise StockAnalysisError(f"Điểm lưới {point} lỗi: {errors[0]}", step="backtest")
        combined = recombine(
            forecasts,
            replay_signals(pd.concat([others, found.signals], ignore_index=True)),
            aggregator=model.aggregator,
            weights=model.weights,
            settings=model.settings,
        )
        for column in ("window_id", "actual"):
            combined[column] = forecasts[column].to_numpy()
        measured.append((point, combined))
    result = {
        "analyzer": grid.analyzer,
        "metric": metric,
        "grid": grid.params,
        "in_sample": inside,
        "out_of_sample": outside,
        "horizons": evaluate_grid(
            measured,
            in_sample=inside,
            out_of_sample=outside,
            metric=metric,
            config=config.sensitivity,
        ),
    }
    report = render_sensitivity_report(
        result,
        run_id=run_id,
        experiment_id=experiment_id,
        n_variants=n_variants,
        n_variants_total=n_variants_total,
        warnings=warnings,
    )
    return GridArtifacts(result, report, sensitivity_figures(result))


@dataclass(frozen=True)
class LearningArtifacts:
    """Kết quả backtest có tự học đã đóng gói: số liệu và báo cáo `learning_report.md`."""

    metrics: dict[str, Any]
    report: str


def run_learning(
    config: AppConfig,
    model: ForecastModel,
    forecasts: pd.DataFrame,
    signals: pd.DataFrame,
    *,
    calendar: TradingCalendar,
    settings: EngineSettings,
    windows: Sequence[EvaluationWindow],
    model_spec_version: str,
    code_version: str,
    created_at: datetime,
    run_id: str,
    experiment_id: str,
    warnings: Sequence[str],
) -> LearningArtifacts:
    """Tái học tuần tự trên tín hiệu engine đã ghi, rồi so với trọng số đều.

    `windows` là mọi cửa sổ của cấu hình, để biết cửa sổ nào còn khóa.
    """
    sessions = calendar.trading_days(
        max(settings.history_start, calendar.valid_from),
        min(settings.cutoff, calendar.valid_through),
    )
    found = learn_walk_forward(
        forecasts,
        signals,
        sessions=sessions,
        anchor=settings.anchor,
        embargo=settings.embargo,
        locked=locked_spans(windows),
        horizons=config.labels.horizons,
        initial_weights=model.weights,
        aggregator=model.aggregator,
        settings=model.settings,
        learning=config.learning,
        model_spec_version=model_spec_version,
        run_id=run_id,
        code_version=code_version,
        created_at=created_at,
    )
    metrics = learning_metrics(
        found,
        forecasts,
        signals,
        horizons=config.labels.horizons,
        aggregator=model.aggregator,
        settings=model.settings,
        bootstrap=config.backtest.bootstrap,
        seed=config.backtest.seed,
    )
    report = render_learning_report(
        metrics, run_id=run_id, experiment_id=experiment_id, warnings=warnings
    )
    return LearningArtifacts(metrics, report)


def locked_spans(windows: Sequence[EvaluationWindow]) -> list[tuple[date, date]]:
    """Ngày đầu và ngày cuối của các cửa sổ còn khóa: nhãn chạm vào đó không được dùng để học."""
    return [(window.start, window.end) for window in windows if window.status == "locked"]


def conclusion(ablation: Mapping[str, Any]) -> str:
    """Một câu kết luận của ablation: phương pháp nào âm rõ, phương pháp nào có ý nghĩa."""
    clearly: set[str] = set()
    useful: set[str] = set()
    for horizon in ablation["horizons"].values():
        clearly |= set(horizon["clearly_negative"])
        useful |= {name for name, entry in horizon["drop"].items() if entry["significant"]}
    negative = ", ".join(sorted(clearly)) or "không có"
    positive = ", ".join(sorted(useful)) or "không có"
    return (
        f"ablation: âm rõ: {negative}; có ích và có ý nghĩa: {positive} "
        f"(m = {ablation['m']}; chỉ là đề xuất, không tự tắt phương pháp nào)"
    )
