"""Dựng dự báo thật đã chấm (`ScoredForecast`) từ bảng dự báo kiểu backtest, cho test scorecard."""

from collections.abc import Mapping, Sequence
from datetime import UTC, datetime, timedelta

import numpy as np
import pandas as pd

from stock_analysis.adapters.storage.sqlite.repository import SqliteRepository
from stock_analysis.backtest.engine import COLUMNS
from stock_analysis.core.models import (
    ALL_SYMBOLS,
    BaselineOutcome,
    ConfigVersion,
    Direction,
    Forecast,
    ForecastLabel,
    ForecastOutcome,
    Instrument,
    LabelRule,
    OutcomeBatch,
    OutcomeStatus,
    RunRecord,
    ScoredForecast,
    SignalOutcome,
)

NOW = datetime(2024, 7, 12, 22, 0, tzinfo=UTC)
RUN = "00000000-0000-4000-8000-000000000001"
CLASSES: tuple[ForecastLabel, ...] = ("UP", "SIDEWAYS", "DOWN")
POINTS = {"UP": (0.6, 0.2, 0.2), "SIDEWAYS": (0.2, 0.6, 0.2), "DOWN": (0.2, 0.2, 0.6)}
DIRECTION: dict[str, Direction] = {"UP": 1, "SIDEWAYS": 0, "DOWN": -1}


def _one_hot(label: ForecastLabel) -> tuple[float, float, float]:
    return (float(label == "UP"), float(label == "SIDEWAYS"), float(label == "DOWN"))


def _baselines(row: pd.Series) -> tuple[BaselineOutcome, ...]:
    found = []
    for name in ("majority", "buy_hold", "persistence", "climatology"):
        label = row[name]
        if name == "climatology":
            shares = (row["climatology_up"], row["climatology_side"], row["climatology_down"])
        else:
            shares = _one_hot(label)
        found.append(
            BaselineOutcome(
                baseline=name,
                predicted_label=label,
                p_up=shares[0],
                p_side=shares[1],
                p_down=shares[2],
            )
        )
    found.append(
        BaselineOutcome(
            baseline="random",
            p_up=row["random_up"],
            p_side=row["random_side"],
            p_down=row["random_down"],
        )
    )
    return tuple(found)


def _signals(row: pd.Series, analyzers: Sequence[str]) -> tuple[SignalOutcome, ...]:
    label: ForecastLabel = row["label"]
    return tuple(
        SignalOutcome(
            signal_id=f"{row['symbol']}-{row['as_of_date']}-{analyzer}",
            analyzer_id=analyzer,
            direction=DIRECTION[label],
            hit=label == row["actual"],
            directional_hit=None if label == "SIDEWAYS" else label == row["actual"],
            brier=0.3,
            informative=label != "SIDEWAYS",
        )
        for analyzer in analyzers
    )


def scored_rows(
    frame: pd.DataFrame,
    *,
    analyzers: Sequence[str] = (),
    spec: str = "spec00000001",
    status: OutcomeStatus = "ok",
) -> list[ScoredForecast]:
    """Mỗi dòng có `actual` của `frame` thành một dự báo thật cùng kết quả của nó (mặc định `ok`;
    `suspect` cần lý do nên được ghi kèm)."""
    rows = []
    for _, row in frame[frame["actual"].notna()].iterrows():
        identifier = f"{spec}-{row['symbol']}-{row['as_of_date']}-{row['horizon']}"
        forecast = Forecast(
            symbol=row["symbol"],
            as_of_date=row["as_of_date"],
            horizon=row["horizon"],
            p_up=row["p_up"],
            p_side=row["p_side"],
            p_down=row["p_down"],
            label=row["label"],
            uncertain=bool(row["uncertain"]),
            confidence=row["confidence"],
            agreement=row["agreement"],
            aggregator_id="weighted_vote",
            label_rule=LabelRule(method="atr", horizon_sessions=5, thr=row["thr"]),
            ref_close=row["ref_close"],
            data_cutoff=row["as_of_date"],
            forecast_id=identifier,
            model_spec_version=spec,
            live_eligible=True,
        )
        outcome = ForecastOutcome(
            outcome_id=f"o-{identifier}",
            forecast_id=identifier,
            status=status,
            reason=None if status == "ok" else "giá bị sửa",
            target_date=row["as_of_date"] + timedelta(days=7),
            actual=row["actual"],
            thr=row["thr"],
            hit=row["label"] == row["actual"],
            directional_hit=None if row["label"] == "SIDEWAYS" else row["label"] == row["actual"],
            brier=0.3,
            run_id=RUN,
            code_version="abc123",
            evaluated_at=NOW,
        )
        rows.append(
            ScoredForecast(
                forecast=forecast,
                outcome=outcome,
                baselines=_baselines(row),
                signals=_signals(row, analyzers),
            )
        )
    return rows


def store_scored(
    repository: SqliteRepository,
    groups: Mapping[str, Sequence[ScoredForecast]],
    *,
    run_id: str = RUN,
) -> None:
    """Ghi dự báo thật và kết quả của từng model spec vào kho (một lần chạy `analyze` chung).

    Mỗi khóa của `groups` là một `model_spec_version`; chỉ ghi được một lần cho mỗi kho.
    """
    rows = [row for found in groups.values() for row in found]
    repository.save_instruments(
        [
            Instrument(symbol=symbol, exchange="HOSE", sector="bank")
            for symbol in sorted({row.forecast.symbol for row in rows})
        ]
    )
    for spec in groups:
        repository.save_config_version(
            ConfigVersion(
                config_version=f"cfg-{spec}",
                model_spec_version=spec,
                snapshot={},
                first_seen_at=NOW,
            )
        )
    repository.save_run(
        RunRecord(
            run_id=run_id,
            step="analyze",
            symbol=ALL_SYMBOLS,
            trigger="manual",
            status="ok",
            started_at=NOW,
        )
    )
    for spec, found in groups.items():
        forecasts = [
            row.forecast.model_copy(
                update={
                    "run_id": run_id,
                    "config_version": f"cfg-{spec}",
                    "code_version": "abc123",
                    "input_hash": "f" * 64,
                    "raw_files_until": NOW,
                    "created_at": NOW,
                }
            )
            for row in found
        ]
        repository.save_forecasts(run_id, [], forecasts)
        repository.save_outcomes(
            [OutcomeBatch(outcome=row.outcome, baselines=row.baselines) for row in found]
        )


def stable_forecasts(
    days: int, *, seed: int, hit: float = 0.7, symbol: str = "AAA", start: str = "2020-01-01"
) -> pd.DataFrame:
    """Một predictor ổn định: mỗi ngày đúng với xác suất cố định `hit`, độc lập giữa các ngày."""
    generator = np.random.default_rng(seed)
    rows = []
    for day in pd.bdate_range(start, periods=days):
        truth = CLASSES[generator.integers(0, 3)]
        label = truth if generator.random() < hit else CLASSES[generator.integers(0, 3)]
        up, side, down = POINTS[label]
        rows.append(
            {
                "symbol": symbol,
                "horizon": "h5",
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
                "actual": truth,
                "majority": "SIDEWAYS",
                "buy_hold": "UP",
                "persistence": "DOWN",
                "climatology": "SIDEWAYS",
                "climatology_up": 0.25,
                "climatology_side": 0.5,
                "climatology_down": 0.25,
                "random_up": 0.25,
                "random_side": 0.5,
                "random_down": 0.25,
            }
        )
    return pd.DataFrame(rows, columns=list(COLUMNS))
