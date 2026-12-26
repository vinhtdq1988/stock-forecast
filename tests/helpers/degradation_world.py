"""Dữ liệu mẫu cho giám sát suy giảm: chuỗi đúng, sai cho trước và ngưỡng đặt sẵn.

Nhãn thật luôn là `UP`, baseline `random` luôn đoán (0,25; 0,5; 0,25) nên có Brier 0,875. Mô hình
đoán đúng có Brier 0,24, đoán sai có Brier 1,04. Với ngưỡng của `store_reference`, mỗi phiên sai
cộng đúng 1 vào CUSUM, mỗi phiên đúng cộng 0.
"""

import uuid
from datetime import date, datetime, time, timedelta
from typing import Any

import pandas as pd

from stock_analysis.adapters.storage.artifacts import FileArtifactStore
from stock_analysis.adapters.storage.sqlite.repository import SqliteRepository
from stock_analysis.backtest.engine import COLUMNS
from stock_analysis.backtest.sequential import SequentialReference
from stock_analysis.core.learned import DriftReference
from stock_analysis.core.models import BacktestRun, ConfigVersion, Experiment
from stock_analysis.pipeline.scorecard import LEARNED_KEY
from tests.helpers.clock import VIETNAM
from tests.helpers.scorecard_rows import NOW, POINTS

SPEC = "specAAAAAAAA"
START = "2024-03-04"
BRIER_RIGHT, BRIER_WRONG, BRIER_BASELINE = 0.24, 1.04, 0.875
LIMIT = 3.9


def frame(pattern: str, *, symbol: str = "AAA", horizon: str = "h5") -> pd.DataFrame:
    """Mỗi ký tự là một phiên: `W` là đoán sai, `R` là đoán đúng."""
    rows = []
    for day, mark in zip(pd.bdate_range(START, periods=len(pattern)), pattern, strict=True):
        label = "UP" if mark == "R" else "DOWN"
        up, side, down = POINTS[label]
        rows.append(
            {
                "symbol": symbol,
                "horizon": horizon,
                "as_of_date": day.date(),
                "window_id": "live",
                "p_up": up,
                "p_side": side,
                "p_down": down,
                "label": label,
                "uncertain": False,
                "confidence": 0.6,
                "agreement": 1.0,
                "ref_close": 1.0,
                "thr": 0.02,
                "actual": "UP",
                "majority": "DOWN",
                "buy_hold": "DOWN",
                "persistence": "DOWN",
                "climatology": "DOWN",
                "climatology_up": 0.25,
                "climatology_side": 0.5,
                "climatology_down": 0.25,
                "random_up": 0.25,
                "random_side": 0.5,
                "random_down": 0.25,
            }
        )
    return pd.DataFrame(rows, columns=list(COLUMNS))


def session_of(count: int) -> date:
    """Phiên mà đúng `count` dự báo đầu tiên đã có kết quả (đáo hạn sau 7 ngày lịch)."""
    day: date = pd.bdate_range(START, periods=count)[-1].date()
    return day + timedelta(days=7)


def evening(day: date) -> datetime:
    return datetime.combine(day, time(22), VIETNAM)


def store_reference(repository: SqliteRepository, *, spec: str = SPEC) -> None:
    reference = SequentialReference(
        mean=BRIER_RIGHT - BRIER_BASELINE,
        sd=BRIER_WRONG - BRIER_RIGHT,
        slack=0.0,
        limit=LIMIT,
        target=1000,
        sessions=400,
    )
    repository.save_drift_reference(
        DriftReference(
            model_spec_version=spec,
            date_from=date(2017, 1, 1),
            date_to=date(2018, 12, 31),
            payload={
                "metrics": {},
                "sequential": {
                    "backtest_run_id": "b1",
                    "arl0_sessions": 500,
                    "horizons": {
                        "h5": {
                            "baseline": "random",
                            "date_from": "2017-01-01",
                            "date_to": "2018-12-31",
                            "reference": reference.model_dump(mode="json"),
                        }
                    },
                },
            },
            created_at=NOW,
        )
    )


def save_backtest(
    repository: SqliteRepository,
    artifacts: FileArtifactStore,
    table: pd.DataFrame,
    *,
    spec: str,
    learned: pd.DataFrame | None = None,
    metrics: dict[str, Any] | None = None,
) -> str:
    """Một lần backtest `ok` đã lưu cho `spec`."""
    if repository.get_experiment("exp-1") is None:
        repository.create_experiment(
            Experiment(
                experiment_id="exp-1", registered_at=NOW, hypothesis="h", success_criteria="c"
            )
        )
    repository.save_config_version(
        ConfigVersion(
            config_version=f"cfg-{spec}", model_spec_version=spec, snapshot={}, first_seen_at=NOW
        )
    )
    run_id = str(uuid.uuid4())
    artifacts.save_backtest(
        run_id,
        forecasts=table,
        metrics={},
        config_yaml="",
        report="",
        figures={},
        learned_forecasts=learned,
    )
    found = {} if learned is None else {LEARNED_KEY: True}
    repository.save_backtest_run(
        BacktestRun(
            run_id=run_id,
            experiment_id="exp-1",
            config_version=f"cfg-{spec}",
            model_spec_version=spec,
            code_version="abc123",
            seed=1,
            data_hash="d" * 64,
            raw_files_until=NOW,
            period="2020-01-01..2021-12-31",
            windows=("2020H1",),
            status="ok",
            result_hash="r" * 64,
            metrics=metrics or found,
            # Mỗi lần lưu sau một giờ, để “lần gần nhất” luôn rõ ràng.
            created_at=NOW + timedelta(hours=len(repository.list_backtest_runs())),
        )
    )
    return run_id
