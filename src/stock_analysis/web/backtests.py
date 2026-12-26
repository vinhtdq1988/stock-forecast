"""Trang danh sách và chi tiết backtest (spec 003, US5). Chỉ đọc.

Báo cáo đọc từ `<backtests_dir>/<run_id>/report.md`. Mã phải có trong sổ backtest, và đường dẫn sau
khi dựng phải nằm đúng một cấp dưới thư mục kết quả, nên không đọc được file nào khác.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from stock_analysis.core.models import BacktestRun
from stock_analysis.core.ports import ExperimentRepository
from stock_analysis.web.views import NotFoundError

REPORT_FILE = "report.md"


@dataclass(frozen=True)
class BacktestsView:
    """Một trang của sổ backtest, mới nhất trước."""

    items: tuple[BacktestRun, ...]
    total: int
    page: int
    page_size: int

    @property
    def pages(self) -> int:
        return max(1, -(-self.total // self.page_size))


@dataclass(frozen=True)
class HorizonResult:
    """Kết quả chính của một khung. `verdict` là `better`, `not_better` hoặc `inconclusive`."""

    horizon: str
    n: int
    balanced_accuracy: float | None
    balanced_ci: tuple[float, float] | None
    brier: float | None
    verdict: str


@dataclass(frozen=True)
class ChampionDifference:
    """Mức cải thiện Brier so với champion lúc chạy; số dương là tốt hơn champion."""

    horizon: str
    sessions: int
    improvement: float | None
    ci: tuple[float, float] | None
    p: float | None


@dataclass(frozen=True)
class BacktestView:
    """`report` là `None` khi lần chạy không có file báo cáo, ví dụ lần chạy lỗi."""

    run: BacktestRun
    horizons: tuple[HorizonResult, ...]
    champion_spec: str | None
    comparison: tuple[ChampionDifference, ...]
    report: str | None


def backtests_view(
    *, repository: ExperimentRepository, page: int = 1, page_size: int
) -> BacktestsView:
    runs = repository.list_backtest_runs()[::-1]
    start = (page - 1) * page_size
    return BacktestsView(tuple(runs[start : start + page_size]), len(runs), page, page_size)


def read_report(directory: Path, run_id: str) -> str | None:
    root = directory.resolve()
    folder = (root / run_id).resolve()
    if folder.parent != root or folder.name != run_id:
        return None
    path = folder / REPORT_FILE
    return path.read_text(encoding="utf-8") if path.is_file() else None


def _pair(value: Any) -> tuple[float, float] | None:
    return None if not value else (float(value[0]), float(value[1]))


def _by_horizon(values: Mapping[str, Any]) -> list[tuple[str, Any]]:
    """Khung ngắn trước. Kho lưu JSON theo thứ tự chữ cái nên `h20` đứng trước `h5`."""
    return sorted(values.get("horizons", {}).items(), key=lambda item: (len(item[0]), item[0]))


def _results(metrics: Mapping[str, Any]) -> tuple[HorizonResult, ...]:
    return tuple(
        HorizonResult(
            horizon=name,
            n=item["n"],
            balanced_accuracy=item["balanced_accuracy"]["value"],
            balanced_ci=_pair(item["balanced_accuracy"]["ci"]),
            brier=item["brier"]["value"],
            verdict=item["verdict"],
        )
        for name, item in _by_horizon(metrics)
    )


def _differences(comparison: Mapping[str, Any]) -> tuple[ChampionDifference, ...]:
    return tuple(
        ChampionDifference(
            horizon=name,
            sessions=item["sessions"],
            improvement=item["improvement"],
            ci=_pair(item["ci"]),
            p=item["p"],
        )
        for name, item in _by_horizon(comparison)
    )


def backtest_view(
    *, repository: ExperimentRepository, run_id: str, backtests_dir: Path
) -> BacktestView:
    run = repository.get_backtest_run(run_id)
    if run is None:
        raise NotFoundError(f"Không có lần backtest {run_id}")
    comparison = run.metrics.get("comparison", {})
    return BacktestView(
        run=run,
        horizons=_results(run.metrics),
        champion_spec=comparison.get("champion_spec"),
        comparison=_differences(comparison),
        report=read_report(backtests_dir, run.run_id),
    )
