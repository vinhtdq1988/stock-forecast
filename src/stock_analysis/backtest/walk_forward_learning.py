"""Backtest có tự học: tái học tuần tự theo mốc rồi gộp lại dự báo (FR-034).

Tại mỗi mốc của `TrainingSchedule`, gọi đúng hàm `refit` mà bước `learn` hằng ngày dùng. Ứng viên
đạt rào chắn được tự áp dụng vì backtest không có người duyệt; ứng viên bị từ chối thì giữ trạng
thái trước. Tín hiệu đã ghi một lần, nên ở đây chỉ gộp lại bằng `recombine`.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any

import numpy as np
import pandas as pd
from pydantic import BaseModel

from stock_analysis.aggregators.frame import calibrated
from stock_analysis.backtest.ablation import Key, recombine, replay_signals
from stock_analysis.backtest.bootstrap import interval
from stock_analysis.backtest.calibration import calibrate_points, points_ece
from stock_analysis.backtest.metrics_probability import brier_rows
from stock_analysis.backtest.ml_training import TrainedModels
from stock_analysis.backtest.refit import (
    RefitOutcome,
    RefitResult,
    Span,
    known_until,
    refit,
)
from stock_analysis.backtest.significance import day_weights, mean_difference_samples
from stock_analysis.backtest.training import CLASSES, TrainingSchedule
from stock_analysis.config.schema import AggregatorConfig, BootstrapConfig, LearningConfig
from stock_analysis.core.forecasting import combine_signals
from stock_analysis.core.learned import Calibration, LearnedParams, LearnedState
from stock_analysis.core.models import Combination, Signal
from stock_analysis.core.ports import Aggregator, AggregatorExtras
from stock_analysis.core.regime import RegimeHistory

__all__ = [
    "LearnedRun",
    "RefitResult",
    "RefitStep",
    "calibrate_points",
    "learn_walk_forward",
    "learning_metrics",
    "replay_forecasts",
]

_POINTS = ["p_up", "p_side", "p_down"]
_CODES = {label: code for code, label in enumerate(CLASSES)}


@dataclass(frozen=True)
class RefitStep:
    """Kết quả của một mốc học. `applied` là trạng thái này được dùng từ mốc đó trở đi."""

    cutoff: date
    outcome: RefitOutcome
    applied: bool
    detail: str
    state: LearnedState | None


@dataclass(frozen=True)
class LearnedRun:
    """`forecasts` cùng số dòng và thứ tự với dự báo của engine, thêm cột `state_id` (trống khi chưa
    có trạng thái nào)."""

    forecasts: pd.DataFrame
    steps: tuple[RefitStep, ...]


class _Calibrated:
    """Bọc bộ tổng hợp để `combine` trả xác suất đã hiệu chỉnh, trước khi chọn nhãn."""

    def __init__(
        self,
        inner: Aggregator,
        calibration: Calibration,
        params: LearnedParams,
        regimes: RegimeHistory | None,
    ) -> None:
        self.id: str = inner.id
        self.version: str = inner.version
        self.Params: type[BaseModel] = inner.Params
        self._inner = inner
        self._calibration = calibration
        self._params = params
        self._regimes = regimes

    def combine(self, signals: Sequence[Signal], weights: Mapping[str, float]) -> Combination:
        """Gộp như bộ tổng hợp gốc rồi áp bộ hiệu chỉnh."""
        # Không có tín hiệu thì không có ngày để tra chế độ; kết quả khi đó cũng không phụ thuộc nó.
        regime = self._regimes.at(signals[0].as_of_date) if self._regimes and signals else None
        extras = AggregatorExtras(regime, self._params)
        return calibrated(combine_signals(self._inner, signals, weights, extras), self._calibration)


def label_table(
    forecasts: pd.DataFrame, sessions: Sequence[date], horizons: Mapping[str, int]
) -> pd.DataFrame:
    """Bảng nhãn cho `refit` từ dự báo của engine: thêm ngày đáo hạn theo lịch giao dịch."""
    positions = {day: number for number, day in enumerate(sessions)}
    days = pd.to_datetime(forecasts["as_of_date"]).dt.date
    targets = [
        sessions[end] if (end := positions[day] + horizons[horizon]) < len(sessions) else None
        for day, horizon in zip(days, forecasts["horizon"], strict=True)
    ]
    return pd.DataFrame(
        {
            "symbol": forecasts["symbol"].to_numpy(),
            "horizon": forecasts["horizon"].to_numpy(),
            "as_of_date": days.to_numpy(),
            "target_date": pd.to_datetime(pd.Series(targets, dtype=object)),
            "actual": forecasts["actual"].to_numpy(),
            "status": "ok",
        }
    )


def learn_walk_forward(
    forecasts: pd.DataFrame,
    signals: pd.DataFrame,
    *,
    sessions: Sequence[date],
    anchor: date,
    embargo: int,
    locked: Sequence[Span],
    horizons: Mapping[str, int],
    initial_weights: Mapping[str, float],
    aggregator: Aggregator,
    settings: AggregatorConfig,
    learning: LearningConfig,
    model_spec_version: str,
    run_id: str,
    code_version: str,
    created_at: datetime,
    trained: TrainedModels | None = None,
    regimes: RegimeHistory | None = None,
    seed: int = 0,
) -> LearnedRun:
    """Học tại mỗi mốc rồi dự báo các ngày từ mốc đó bằng trạng thái đang dùng.

    `regimes` là chế độ thị trường từng phiên, chỉ cách tổng hợp cần ngữ cảnh mới dùng.

    `trained` là mô hình engine đã huấn luyện cho đúng các mốc này, để ghi vào trạng thái học.

    `sessions` là mọi phiên đến ngày cắt dữ liệu; `forecasts` cần các cột khóa và `actual`.
    """
    days = pd.to_datetime(forecasts["as_of_date"]).dt.date
    schedule = TrainingSchedule(sessions, anchor=anchor, refit_every=learning.refit_every)
    cutoff_of = {day: sessions[max(schedule.refit_position(day), 0)] for day in days.unique()}
    labels = label_table(forecasts, sessions, horizons)
    replayed = replay_signals(signals)
    learned_at = None if trained is None else trained.learned_at(days)

    parent: LearnedState | None = None
    tried: list[str] = []
    steps: list[RefitStep] = []
    active: dict[date, LearnedState | None] = {}
    for cutoff in sorted(set(cutoff_of.values())):
        found = refit(
            signals,
            labels,
            model_spec_version=model_spec_version,
            cutoff=cutoff,
            known_until=known_until(sessions, cutoff, embargo=embargo),
            locked=locked,
            parent=parent,
            initial_weights=initial_weights,
            horizons=horizons,
            aggregator=aggregator,
            settings=settings,
            learning=learning,
            run_id=run_id,
            code_version=code_version,
            created_at=created_at,
            known_fingerprints=tried,
            replayed=replayed,
            models=None if trained is None else trained.outcomes[cutoff],
            regimes=regimes,
            learned_at=learned_at,
            seed=seed,
        )
        applied = found.outcome == "candidate"
        if applied:
            parent = found.state
        if found.state is not None:
            tried.append(found.data_fingerprint)
        steps.append(RefitStep(cutoff, found.outcome, applied, found.detail, found.state))
        active[cutoff] = parent

    chosen = [active[cutoff_of[day]] for day in days]
    names = pd.Series([state.state_id if state else None for state in chosen], dtype=object)
    states = {state.state_id: state for state in chosen if state}
    frame = _forecast(
        forecasts,
        names,
        replayed,
        {
            (name, horizon): params
            for name, state in states.items()
            for horizon, params in state.params.items()
        },
        LearnedParams(weights=dict(initial_weights)),
        aggregator=aggregator,
        settings=settings,
        regimes=regimes,
    )
    return LearnedRun(frame.assign(state_id=names.to_numpy()), tuple(steps))


def _forecast(
    forecasts: pd.DataFrame,
    names: pd.Series,
    replayed: Mapping[Key, Sequence[Signal]],
    params: Mapping[tuple[str, str], LearnedParams],
    initial: LearnedParams,
    *,
    aggregator: Aggregator,
    settings: AggregatorConfig,
    regimes: RegimeHistory | None,
) -> pd.DataFrame:
    """Gộp lại từng nhóm (trạng thái, khung) với trọng số và bộ hiệu chỉnh riêng của nhóm đó."""
    rows = forecasts[["symbol", "horizon", "as_of_date"]].reset_index(drop=True)
    parts = []
    for (name, horizon), part in rows.groupby([names.fillna(""), "horizon"], sort=True):
        own = params.get((str(name), str(horizon)), initial)
        found = recombine(
            part,
            replayed,
            aggregator=aggregator
            if own.calibration is None
            else _Calibrated(aggregator, own.calibration, own, regimes),
            weights=own.weights,
            settings=settings,
            analyzers=set(own.weights),
            params=own,
            regimes=regimes,
        )
        parts.append(found.set_index(part.index))
    return pd.concat(parts).sort_index()


def replay_forecasts(
    signals: pd.DataFrame,
    *,
    state: LearnedState | None,
    initial_weights: Mapping[str, float],
    aggregator: Aggregator,
    settings: AggregatorConfig,
    regimes: RegimeHistory | None = None,
) -> pd.DataFrame:
    """Dự báo của mọi (mã, khung, ngày) có trong bảng tín hiệu, khi dùng trạng thái `state`."""
    rows = signals[["symbol", "horizon", "as_of_date"]].drop_duplicates().reset_index(drop=True)
    params = {} if state is None else {("", name): item for name, item in state.params.items()}
    return _forecast(
        rows,
        pd.Series([""] * len(rows), dtype=object),
        replay_signals(signals),
        params,
        LearnedParams(weights=dict(initial_weights)),
        aggregator=aggregator,
        settings=settings,
        regimes=regimes,
    )


def _by_day(values: np.ndarray, days: np.ndarray) -> np.ndarray:
    """Trung bình theo ngày: các mã cùng ngày không độc lập nên được gom lại trước."""
    _, index = np.unique(days, return_inverse=True)
    totals: np.ndarray = np.bincount(index, weights=values) / np.bincount(index)
    return totals


def _gain(
    base: np.ndarray, ours: np.ndarray, days: np.ndarray, table: np.ndarray, confidence: float
) -> dict[str, Any]:
    """`Brier(đối chứng) − Brier(tự học)`: số dương nghĩa là tự học tốt hơn."""
    samples = mean_difference_samples(_by_day(base - ours, days), table)
    return {"value": float((base - ours).mean()), "ci": interval(samples, confidence)}


def learning_metrics(
    run: LearnedRun,
    forecasts: pd.DataFrame,
    signals: pd.DataFrame,
    *,
    horizons: Mapping[str, int],
    aggregator: Aggregator,
    settings: AggregatorConfig,
    bootstrap: BootstrapConfig,
    seed: int,
    regimes: RegimeHistory | None = None,
) -> dict[str, Any]:
    """Số liệu của `metrics.learning`: so với trọng số đều, ECE trước và sau, diễn biến trọng số.

    Chỉ tính các ngày đã có trạng thái học và đã có nhãn. `gain_weights` bỏ phần hiệu chỉnh, để biết
    cải thiện đến từ trọng số hay từ hiệu chỉnh.
    """
    replayed = replay_signals(signals)
    states = {step.state.state_id: step.state for step in run.steps if step.state}
    truth = forecasts["actual"].map(_CODES)
    found: dict[str, Any] = {}
    for horizon, sessions in horizons.items():
        kept = (
            (forecasts["horizon"] == horizon).to_numpy()
            & truth.notna().to_numpy()
            & run.forecasts["state_id"].notna().to_numpy()
        )
        ours = run.forecasts[kept]
        if ours.empty:
            nothing = {"value": None, "ci": None}
            found[horizon] = {
                "n_days": 0,
                "n_effective": 0.0,
                "brier_equal": None,
                "brier_learned_raw": None,
                "brier_learned": None,
                "gain": nothing,
                "gain_weights": dict(nothing),
                "ece_before": None,
                "ece_after": None,
            }
            continue
        actual = truth[kept].to_numpy().astype(np.int64)
        days = np.array(
            pd.to_datetime(ours["as_of_date"]).dt.date.tolist(), dtype="datetime64[D]"
        ).astype(np.int64)
        names = sorted(next(iter(states.values())).params[horizon].weights)
        rows = ours.reset_index(drop=True)
        equal = recombine(
            rows,
            replayed,
            aggregator=aggregator,
            weights=dict.fromkeys(names, 1.0),
            settings=settings,
            analyzers=set(names),
        )
        raw = _forecast(
            rows,
            rows["state_id"],
            replayed,
            {
                (name, horizon): state.params[horizon].model_copy(update={"calibration": None})
                for name, state in states.items()
            },
            LearnedParams(weights=dict.fromkeys(names, 1.0)),
            aggregator=aggregator,
            settings=settings,
            regimes=regimes,
        )
        points = {
            name: table[_POINTS].to_numpy(dtype=float)
            for name, table in (("equal", equal), ("raw", raw), ("learned", ours))
        }
        brier = {name: brier_rows(actual, values) for name, values in points.items()}
        n_days = len(np.unique(days))
        table = day_weights(
            n_days,
            block=bootstrap.block_multiple * sessions,
            samples=bootstrap.samples,
            seed=seed,
        )
        found[horizon] = {
            "n_days": n_days,
            "n_effective": n_days / sessions,
            "brier_equal": float(brier["equal"].mean()),
            "brier_learned_raw": float(brier["raw"].mean()),
            "brier_learned": float(brier["learned"].mean()),
            "gain": _gain(brier["equal"], brier["learned"], days, table, bootstrap.confidence),
            "gain_weights": _gain(brier["equal"], brier["raw"], days, table, bootstrap.confidence),
            "ece_before": points_ece(actual, points["raw"]),
            "ece_after": points_ece(actual, points["learned"]),
        }
    return {
        "horizons": found,
        "steps": [
            {
                "cutoff": step.cutoff.isoformat(),
                "outcome": step.outcome,
                "applied": step.applied,
                "detail": step.detail,
                "state_id": step.state.state_id if step.state else None,
                "weights": {
                    name: dict(params.weights)
                    for name, params in (step.state.params if step.state else {}).items()
                },
            }
            for step in run.steps
        ],
    }
