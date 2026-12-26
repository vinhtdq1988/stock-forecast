"""Bước scorecard: chấm bảng điểm của dự báo thật, riêng cho từng `model_spec_version` (FR-019).

Thống kê của hai model spec không bao giờ gộp. Mỗi model spec có dự báo thật được tính riêng, so
với lần backtest `ok` gần nhất có cùng model spec, rồi lưu một snapshot cho ngày dữ liệu mới nhất.
Cùng dữ liệu cho cùng snapshot: hạt giống bootstrap lấy từ `backtest.seed` và ngày dữ liệu.
"""

import hashlib
import logging
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date

import pandas as pd

from stock_analysis.backtest.scorecard import ScorecardSettings, build_scorecard
from stock_analysis.config.schema import AppConfig
from stock_analysis.core import run_context
from stock_analysis.core.models import BacktestRun, ScorecardSnapshot, ScoredForecast
from stock_analysis.core.ports import ArtifactStore, Clock, ScorecardRunRepository, SnapshotWrite

logger = logging.getLogger(__name__)

NO_OUTCOMES = "chưa có dự báo đáo hạn"


@dataclass
class ScorecardResult:
    """Kết quả một lần chạy: snapshot của từng model spec và cách mỗi snapshot được ghi."""

    run_id: str
    snapshots: list[ScorecardSnapshot] = field(default_factory=list)
    written: dict[str, SnapshotWrite] = field(default_factory=dict)

    @property
    def summary(self) -> str:
        if not self.snapshots:
            return f"scorecard: {NO_OUTCOMES}"
        parts = ", ".join(f"{spec} {how}" for spec, how in self.written.items())
        return f"scorecard: {len(self.snapshots)} model spec ({parts})"


def settings_of(config: AppConfig, data_day: date) -> ScorecardSettings:
    """Cài đặt tính scorecard. Hạt giống là `backtest.seed` cộng ngày dữ liệu, nên cùng dữ liệu
    cho cùng kết quả."""
    monitoring = config.monitoring
    return ScorecardSettings(
        horizons=config.labels.horizons,
        windows=monitoring.scorecard_windows,
        band=monitoring.scorecard_band,
        min_effective_samples=monitoring.min_effective_samples,
        bootstrap=config.backtest.bootstrap,
        seed=(config.backtest.seed + data_day.toordinal()) % 2**32,
    )


def data_day_of(rows: Sequence[ScoredForecast]) -> date:
    """Ngày dữ liệu: phiên đáo hạn muộn nhất đã có kết quả (không có thì ngày dự báo muộn nhất)."""
    return max(row.outcome.target_date or row.forecast.as_of_date for row in rows)


def outcomes_digest(
    rows: Sequence[ScoredForecast], settings: ScorecardSettings, backtest_run_id: str | None
) -> str:
    """Dấu vân tay của mọi thứ làm đổi bảng điểm: tập kết quả (bất biến, nên mã là đủ), cài đặt
    và lần backtest dùng làm dải."""
    parts = [
        *sorted(row.outcome.outcome_id or "" for row in rows),
        repr(settings),
        backtest_run_id or "",
    ]
    return hashlib.sha256("\n".join(parts).encode()).hexdigest()


# Khóa của `metrics`, chỉ có khi cách tổng hợp phải học: lần chạy có kèm dự báo đã học hay không.
LEARNED_KEY = "learned_forecasts"


def latest_backtest(repository: ScorecardRunRepository, spec: str) -> BacktestRun | None:
    """Lần backtest `ok` gần nhất có cùng `model_spec_version`; chưa có thì `None`.

    Bỏ lần chạy mà mô hình phải học nhưng chưa được học: dự báo của nó là của bỏ phiếu."""
    runs = [
        run
        for run in repository.list_backtest_runs()
        if run.status == "ok"
        and run.model_spec_version == spec
        and run.metrics.get(LEARNED_KEY) is not False
    ]
    return max(runs, key=lambda run: run.created_at, default=None)


def operating_forecasts(artifacts: ArtifactStore, run: BacktestRun) -> pd.DataFrame:
    """Dự báo của backtest giống lúc vận hành nhất: bản đã học nếu mô hình phải học."""
    if not run.metrics.get(LEARNED_KEY):
        return artifacts.load_forecasts(run.run_id)
    found = artifacts.load_learned_forecasts(run.run_id)
    if found is None:
        raise FileNotFoundError(f"Lần backtest {run.run_id} thiếu bảng dự báo đã học")
    return found


def run_scorecard(
    *,
    repository: ScorecardRunRepository,
    artifacts: ArtifactStore,
    config: AppConfig,
    clock: Clock,
    code_version: str,
) -> ScorecardResult:
    """Tính và lưu snapshot cho từng model spec có dự báo thật đã đáo hạn.

    Chưa có dự báo đáo hạn thì không ghi gì. Lần backtest không đọc được thì scorecard vẫn chạy,
    chỉ không có dải (ghi cảnh báo vào nhật ký).
    """
    run_id = run_context.current().run_id or run_context.start_run()
    result = ScorecardResult(run_id)
    by_spec: dict[str, list[ScoredForecast]] = defaultdict(list)
    for row in repository.scoring_rows():
        if row.forecast.model_spec_version:
            by_spec[row.forecast.model_spec_version].append(row)

    for spec, rows in sorted(by_spec.items()):
        data_day = data_day_of(rows)
        settings = settings_of(config, data_day)
        run = latest_backtest(repository, spec)
        frame: pd.DataFrame | None = None
        if run is not None:
            try:
                frame = operating_forecasts(artifacts, run)
            except Exception as error:  # file lỗi hay mất: vẫn chấm điểm, chỉ không có dải
                logger.warning(
                    "không đọc được dự báo của backtest",
                    extra={"event": "scorecard_backtest_unreadable", "backtest": run.run_id},
                    exc_info=error,
                )
                run, frame = None, None
        snapshot = ScorecardSnapshot(
            data_day=data_day,
            model_spec_version=spec,
            backtest_run_id=None if run is None else run.run_id,
            outcomes_digest=outcomes_digest(rows, settings, None if run is None else run.run_id),
            payload=build_scorecard(rows, backtest=frame, settings=settings),
            run_id=run_id,
            code_version=code_version,
            created_at=clock.now(),
        )
        result.written[spec] = repository.save_snapshot(snapshot)
        result.snapshots.append(snapshot)
    return result
