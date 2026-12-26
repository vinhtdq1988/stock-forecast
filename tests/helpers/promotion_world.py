"""Kho có một challenger đủ mọi bằng chứng để promotion; mỗi test làm thiếu đi một thứ."""

import uuid
from collections.abc import Mapping
from datetime import UTC, date, datetime
from typing import Any

from stock_analysis.adapters.storage.sqlite.repository import SqliteRepository
from stock_analysis.core.challenger import Challenger, ChallengerEvent
from stock_analysis.core.models import BacktestRun, ConfigVersion, Experiment, Forecast
from tests.helpers.challenger_world import champion_forecasts, outcomes, sessions
from tests.helpers.report_world import HORIZONS, forecast, store, symbols
from tests.helpers.scorecard_rows import NOW, RUN

REGISTERED_AT = datetime(2024, 3, 1, 3, tzinfo=UTC)
EXPERIMENT = "ung-vien"
OVERLAY: dict[str, Any] = {"aggregator": {"p_min": 0.5}}
THRESHOLDS: dict[str, Any] = {
    "champion_challenger.non_inferiority_margin": 0.01,
    "champion_challenger.min_shadow_sessions": 20,
    "significance.alpha": 0.05,
}


def horizon(improvement: float, p: float, *, samples: int = 10_000) -> dict[str, Any]:
    return {
        "sessions": 300,
        "pairs": 1500,
        "enough": True,
        "improvement": improvement,
        "ci": [improvement - 0.01, improvement + 0.01],
        "p": p,
        "significant": False,
        "block": 20,
        "samples": samples,
    }


def backtest_run(
    spec: str,
    champion: str,
    horizons: Mapping[str, Any] | None = None,
    *,
    code: str = "abc123",
    experiment: str = EXPERIMENT,
    windows: tuple[str, ...] = ("W1",),
    config_of: str | None = None,
) -> BacktestRun:
    """`config_of` là spec đã có bản cấu hình trong kho, mặc định là `spec`."""
    found = horizons or {"h5": horizon(0.02, 0.0001), "h20": horizon(0.0, 0.4)}
    return BacktestRun(
        run_id=str(uuid.uuid4()),
        experiment_id=experiment,
        config_version=f"cfg-{config_of or spec}",
        model_spec_version=spec,
        code_version=code,
        seed=1,
        data_hash="d" * 64,
        raw_files_until=NOW,
        period="2020",
        windows=windows,
        status="ok",
        result_hash="e" * 64,
        metrics={"comparison": {"champion_spec": champion, "horizons": dict(found)}},
        created_at=NOW,
    )


def shadow_forecasts(spec: str, *, skip: frozenset[date] = frozenset()) -> list[Forecast]:
    """Challenger luôn đoán đi ngang, đúng với giá trong dữ liệu mẫu, nên tốt hơn champion."""
    return [
        forecast(symbol, day, name, "SIDEWAYS", spec=spec).model_copy(
            update={"role": "challenger", "experiment_id": EXPERIMENT}
        )
        for day in sessions()
        if day not in skip
        for symbol in symbols()
        for name in HORIZONS
    ]


def fill_ready(
    repository: SqliteRepository,
    *,
    champion: str,
    spec: str,
    thresholds: Mapping[str, Any] | None = None,
    run: BacktestRun | None = None,
    skip: frozenset[date] = frozenset(),
    overlay: Mapping[str, Any] = OVERLAY,
    learned: Mapping[date, str] | None = None,
) -> None:
    """Ghi champion, challenger đang mở, dự báo đã chấm của cả hai và một backtest đạt.

    `learned` là trạng thái học mà dự báo của challenger ở từng phiên đã dùng.
    """
    mine = [
        forecast(item.symbol, item.as_of_date, item.horizon, item.label, spec=champion)
        for item in champion_forecasts()
    ]
    store(repository, mine)
    repository.save_outcomes(outcomes(mine))
    repository.create_experiment(
        Experiment(
            experiment_id=EXPERIMENT,
            registered_at=REGISTERED_AT,
            hypothesis="mô hình mới tốt hơn",
            success_criteria="Brier thấp hơn",
            data_region=("W1",),
            registered_thresholds=dict(THRESHOLDS if thresholds is None else thresholds),
            registered_spec=spec,
        )
    )
    repository.save_config_version(
        ConfigVersion(
            config_version=f"cfg-{spec}", model_spec_version=spec, snapshot={}, first_seen_at=NOW
        )
    )
    repository.save_challenger(
        Challenger(
            model_spec_version=spec,
            experiment_id=EXPERIMENT,
            overlay=dict(overlay),
            created_at=REGISTERED_AT,
        ),
        ChallengerEvent(
            model_spec_version=spec,
            experiment_id=EXPERIMENT,
            kind="opened",
            actor="vinh",
            at=REGISTERED_AT,
        ),
    )
    shadow = [
        item.model_copy(update={"learned_state_version": (learned or {}).get(item.as_of_date)})
        for item in shadow_forecasts(spec, skip=skip)
    ]
    repository.save_forecasts(RUN, [], shadow)
    repository.save_outcomes(outcomes(shadow))
    repository.save_backtest_run(run or backtest_run(spec, champion))
