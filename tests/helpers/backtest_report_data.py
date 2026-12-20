"""Số liệu dựng sẵn cho test khối cảnh báo, báo cáo và kho kết quả."""

from dataclasses import replace
from datetime import datetime
from typing import Any

import pandas as pd

from stock_analysis.backtest.evaluate import evaluate
from stock_analysis.pipeline.experiments import ThresholdDiff
from stock_analysis.reporting.backtest_report import (
    ReportData,
    SymbolFacts,
)
from stock_analysis.reporting.backtest_warnings import WarningFacts, backtest_warnings
from tests.helpers.backtest_frames import BOOTSTRAP, WINDOWS, forecasts
from tests.helpers.clock import VIETNAM

RUN_ID = "11111111-2222-3333-4444-555555555555"
DIRECTORY = f"D:/ket qua/backtests/{RUN_ID}"


def warning_facts(**changes: Any) -> WarningFacts:
    facts = WarningFacts(
        symbols=("MBB", "TCB", "CTG", "SSI", "HPG"),
        sectors=("bank", "bank", "bank", "securities", "steel"),
        unverified_events=7,
        holdout_opened=1,
        holdout_remaining=2,
        n_variants=3,
        n_variants_total=11,
        difference=ThresholdDiff(),
        missing={},
    )
    return replace(facts, **changes)


def report_data(**changes: Any) -> ReportData:
    frame = forecasts()
    horizons = evaluate(frame, horizons={"h5": 5}, windows=WINDOWS, bootstrap=BOOTSTRAP, seed=42)
    data = ReportData(
        run_id=RUN_ID,
        experiment_id="phase1",
        created_at=datetime(2026, 12, 20, 10, tzinfo=VIETNAM),
        windows=tuple(WINDOWS),
        horizons=horizons,
        next_step=None,
        next_step_reason="Thiếu cửa sổ trước mốc khóa: 2017H1",
        holdout=False,
        symbols=(
            SymbolFacts("AAA", "2015-01-05", "2020-06-30", 3, 1, 2, 5, 4),
            SymbolFacts("BBB", "2015-01-05", "2020-06-30", 0, 0, 0, 1, 0),
        ),
        missing_data=("Chỉ số VN30 không có trong dữ liệu; chỉ dùng VNINDEX.",),
        warnings=backtest_warnings(warning_facts()),
        config_version="abc123abc123",
        model_spec_version="def456def456",
        data_hash="d" * 64,
        raw_files_until="2026-12-19T22:00:00+07:00",
        code_commit="0123456789ab",
        code_dirty=True,
        seed=42,
        libraries={"pandas": "3.0.0", "numpy": "2.4.0"},
        directory=DIRECTORY,
        replay_range=("2019-07-01", "2020-06-30"),
        result_hash="e" * 64,
        figures={"reliability_h5": "figures/reliability_h5.png"},
    )
    return replace(data, **changes)


def sample_metrics() -> dict[str, Any]:
    data = report_data()
    return {
        "run_id": data.run_id,
        "data_hash": data.data_hash,
        "experiment_id": data.experiment_id,
        "n_variants": 3,
        "n_variants_total": 11,
        "windows": [
            {
                "id": w.window_id,
                "start": w.start.isoformat(),
                "end": w.end.isoformat(),
                "actual_sessions": w.actual_sessions,
                "status": w.status,
            }
            for w in data.windows
        ],
        "horizons": data.horizons,
        "next_step": None,
        "next_step_reason": data.next_step_reason,
        "warnings": list(data.warnings),
    }


def sample_forecasts(run_id: str = RUN_ID) -> pd.DataFrame:
    frame = forecasts()
    frame.insert(0, "run_id", run_id)
    return frame
