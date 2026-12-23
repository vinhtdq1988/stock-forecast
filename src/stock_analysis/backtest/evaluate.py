"""Ghép các chỉ số thành khung `horizons` của `metrics.json` (F7.02, F7.03).

Mọi chỉ số tính trên tất cả dự báo đã có nhãn, gồm cả dự báo “không chắc chắn”. Kết quả chỉ
gồm kiểu ghi được ra JSON; chỗ không tính được để trống, không ghi 0.
"""

from collections.abc import Mapping, Sequence
from typing import Any

import numpy as np
import pandas as pd

from stock_analysis.backtest.baselines import BASELINES
from stock_analysis.backtest.bootstrap import block_weights, effective_sample_size, interval
from stock_analysis.backtest.metrics_classification import (
    accuracy,
    balanced_accuracy,
    confusion_matrix,
    number,
    per_class,
    ratio,
)
from stock_analysis.backtest.metrics_directional import directional, directional_arrays
from stock_analysis.backtest.metrics_probability import (
    brier_rows,
    calibration_bins,
    expected_calibration_error,
    log_loss_rows,
)
from stock_analysis.backtest.training import CLASSES
from stock_analysis.backtest.verdict import judge, overall
from stock_analysis.backtest.windows import EvaluationWindow
from stock_analysis.config.schema import BootstrapConfig

_PARTS = ("up", "side", "down")


def _codes(labels: pd.Series) -> np.ndarray:
    return np.array([CLASSES.index(label) for label in labels], dtype=np.int64)


class ScoredFrame:
    """Các dự báo đã có nhãn của một khung, dưới dạng mảng. Công khai để scorecard dùng lại."""

    def __init__(self, frame: pd.DataFrame) -> None:
        self.frame = frame
        self.truth = _codes(frame["actual"])
        self.predicted = _codes(frame["label"])
        self.points = frame[["p_up", "p_side", "p_down"]].to_numpy(dtype=float)
        self.brier = brier_rows(self.truth, self.points)
        self.log_loss = log_loss_rows(self.truth, self.points)
        eye = np.eye(len(CLASSES))
        self.shares = {"model": eye[self.predicted]}
        for name in ("majority", "buy_hold", "persistence", "climatology"):
            self.shares[name] = eye[_codes(frame[name])]
        self.shares["random"] = frame[[f"random_{part}" for part in _PARTS]].to_numpy(dtype=float)
        self.climatology_brier = brier_rows(
            self.truth, frame[[f"climatology_{part}" for part in _PARTS]].to_numpy(dtype=float)
        )

    def confusion(self, name: str, chosen: np.ndarray) -> np.ndarray:
        return confusion_matrix(self.truth[chosen], self.shares[name][chosen])

    def summary(self, chosen: np.ndarray) -> dict[str, Any]:
        """Các con số chính (không có khoảng tin cậy) của một phần dự báo."""
        model = self.confusion("model", chosen)
        found = directional(model)
        return {
            "n": int(chosen.sum()),
            "accuracy": number(accuracy(model)),
            "balanced_accuracy": number(balanced_accuracy(model)),
            "coverage": found["coverage"],
            "hit_rate": found["hit_rate"],
            "base_rate": found["base_rate"],
            "brier": number(ratio(self.brier[chosen].sum(), chosen.sum())),
            "baselines": {
                name: number(balanced_accuracy(self.confusion(name, chosen))) for name in BASELINES
            },
        }


class DayResampler:
    """Bootstrap theo ngày: gom số liệu theo ngày một lần rồi cộng theo từng mẫu. Công khai để
    scorecard dùng lại đúng công thức của backtest."""

    def __init__(
        self, scored: ScoredFrame, *, block: int, settings: BootstrapConfig, seed: int
    ) -> None:
        self.scored = scored
        self.confidence = settings.confidence
        self.day, days = pd.factorize(scored.frame["as_of_date"], sort=True)
        self.days = len(days)
        self.weights = block_weights(self.days, block=block, samples=settings.samples, seed=seed)

    def confusion(self, name: str, chosen: np.ndarray) -> np.ndarray:
        """Chồng bảng nhầm lẫn, một bảng cho mỗi mẫu."""
        by_day = np.zeros((self.days, len(CLASSES), len(CLASSES)))
        np.add.at(
            by_day,
            (self.day[chosen], self.scored.truth[chosen]),
            self.scored.shares[name][chosen],
        )
        return np.tensordot(self.weights, by_day, axes=1)

    def mean(self, values: np.ndarray, chosen: np.ndarray) -> np.ndarray:
        """Trung bình của `values` trong từng mẫu."""
        total, count = np.zeros(self.days), np.zeros(self.days)
        np.add.at(total, self.day[chosen], values[chosen])
        np.add.at(count, self.day[chosen], 1.0)
        return ratio(self.weights @ total, self.weights @ count)

    def interval(self, samples: np.ndarray) -> list[float] | None:
        return interval(samples, self.confidence)


def _groups(frame: pd.DataFrame, keys: pd.Series) -> dict[str, np.ndarray]:
    return {str(key): (keys == key).to_numpy() for key in sorted(set(keys))}


def _label_distribution(scored: ScoredFrame) -> dict[str, dict[str, dict[str, int]]]:
    found: dict[str, dict[str, dict[str, int]]] = {}
    frame = scored.frame
    for symbol, day, label in zip(
        frame["symbol"], frame["as_of_date"], frame["actual"], strict=True
    ):
        counts = found.setdefault(symbol, {}).setdefault(str(day.year), dict.fromkeys(CLASSES, 0))
        counts[label] += 1
    return found


def _empty() -> dict[str, Any]:
    nothing = {"value": None, "ci": None}
    baseline = {
        "balanced_accuracy": None,
        "diff": None,
        "ci": None,
        "windows_better": 0,
        "verdict": "inconclusive",
    }
    return {
        "n": 0,
        "n_effective": None,
        "sessions": 0,
        "coverage": None,
        "balanced_accuracy": dict(nothing),
        "accuracy": dict(nothing),
        "brier": dict(nothing),
        "log_loss": None,
        "ece": None,
        "directional": {"hit_rate": None, "base_rate": None, "diff": None, "ci": None},
        "baselines": {name: dict(baseline) for name in BASELINES},
        "verdict": "inconclusive",
        "per_class": per_class(np.zeros((len(CLASSES), len(CLASSES)))),
        "confusion": np.zeros((len(CLASSES), len(CLASSES))).tolist(),
        "calibration": [],
        "by_window": {},
        "by_year": {},
        "by_symbol": {},
        "by_certainty": {},
        "label_distribution": {},
    }


def _horizon(
    frame: pd.DataFrame,
    *,
    sessions_ahead: int,
    windows: Sequence[EvaluationWindow],
    bootstrap: BootstrapConfig,
    seed: int,
) -> dict[str, Any]:
    scored = ScoredFrame(frame[frame["actual"].notna()].reset_index(drop=True))
    frame = scored.frame
    if frame.empty:
        return _empty()
    resampler = DayResampler(
        scored, block=bootstrap.block_multiple * sessions_ahead, settings=bootstrap, seed=seed
    )
    everything = np.ones(len(frame), dtype=bool)
    model = scored.confusion("model", everything)
    model_samples = resampler.confusion("model", everything)
    balanced = number(balanced_accuracy(model))
    balanced_samples = balanced_accuracy(model_samples)
    accuracy_value, accuracy_samples = accuracy(model), accuracy(model_samples)
    brier_samples = resampler.mean(scored.brier, everything)
    _, hit_samples, base_samples = directional_arrays(model_samples)
    found = directional(model)
    directional_ci = resampler.interval(hit_samples - base_samples)

    by_window = {
        window.window_id: chosen
        for window in windows
        if (chosen := (frame["window_id"] == window.window_id).to_numpy()).any()
    }
    baselines: dict[str, dict[str, Any]] = {}
    for name in BASELINES:
        value = number(balanced_accuracy(scored.confusion(name, everything)))
        difference = balanced_samples - balanced_accuracy(resampler.confusion(name, everything))
        ci = resampler.interval(difference)
        better = sum(
            bool(
                balanced_accuracy(scored.confusion("model", chosen))
                > balanced_accuracy(scored.confusion(name, chosen))
            )
            for chosen in by_window.values()
        )
        baselines[name] = {
            "balanced_accuracy": value,
            "diff": None if value is None or balanced is None else balanced - value,
            "ci": ci,
            "windows_better": better,
            "verdict": judge(ci, directional_ci),
        }
    baselines["climatology"]["brier"] = float(scored.climatology_brier.mean())

    bins = calibration_bins(scored.truth, scored.points, scored.predicted)
    effective = effective_sample_size(float(accuracy_value), accuracy_samples)
    symbols = {}
    for symbol, chosen in _groups(frame, frame["symbol"]).items():
        symbols[symbol] = scored.summary(chosen) | {
            "accuracy_ci": resampler.interval(accuracy(resampler.confusion("model", chosen))),
            "brier_ci": resampler.interval(resampler.mean(scored.brier, chosen)),
        }
    lengths = {window.window_id: window.actual_sessions for window in windows}
    uncertain = frame["uncertain"].to_numpy(dtype=bool)

    return {
        "n": len(frame),
        "n_effective": None if effective is None else round(effective),
        "sessions": resampler.days,
        "coverage": found["coverage"],
        "balanced_accuracy": {"value": balanced, "ci": resampler.interval(balanced_samples)},
        "accuracy": {
            "value": number(accuracy_value),
            "ci": resampler.interval(accuracy_samples),
        },
        "brier": {
            "value": float(scored.brier.mean()),
            "ci": resampler.interval(brier_samples),
        },
        "log_loss": float(scored.log_loss.mean()),
        "ece": expected_calibration_error(bins),
        "directional": {
            "hit_rate": found["hit_rate"],
            "base_rate": found["base_rate"],
            "diff": found["diff"],
            "ci": directional_ci,
        },
        "baselines": baselines,
        "verdict": overall([item["verdict"] for item in baselines.values()]),
        "per_class": per_class(model),
        "confusion": model.tolist(),
        "calibration": bins,
        "by_window": {
            name: scored.summary(chosen) | {"actual_sessions": lengths[name]}
            for name, chosen in by_window.items()
        },
        "by_year": {
            year: scored.summary(chosen)
            for year, chosen in _groups(
                frame, frame["as_of_date"].map(lambda day: day.year)
            ).items()
        },
        "by_symbol": symbols,
        "by_certainty": {
            "certain": scored.summary(~uncertain),
            "uncertain": scored.summary(uncertain),
        },
        "label_distribution": _label_distribution(scored),
    }


def evaluate(
    forecasts: pd.DataFrame,
    *,
    horizons: Mapping[str, int],
    windows: Sequence[EvaluationWindow],
    bootstrap: BootstrapConfig,
    seed: int,
) -> dict[str, dict[str, Any]]:
    """Chỉ số và kết luận của từng khung. `forecasts` có các cột của `engine.COLUMNS`.

    `horizons` là số phiên của mỗi khung; khối bootstrap dài `block_multiple` lần số đó.
    """
    return {
        name: _horizon(
            forecasts[forecasts["horizon"] == name],
            sessions_ahead=sessions_ahead,
            windows=windows,
            bootstrap=bootstrap,
            seed=seed,
        )
        for name, sessions_ahead in horizons.items()
    }
