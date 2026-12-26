"""Chọn mẫu, huấn luyện và hiệu chỉnh mô hình `ml_trend` tại từng mốc học (spec 003, FR-005–FR-007).

Mô hình tại mốc `T` chỉ phụ thuộc dữ liệu đến `T`, tham số và seed, không phụ thuộc bản học trước.
Vì vậy backtest và vận hành cho cùng mô hình. Mỗi khung có một mô hình chung cho mọi mã.
"""

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date

import numpy as np
import pandas as pd

from stock_analysis.backtest.calibration import calibrate_points, fit_calibration
from stock_analysis.backtest.holdout import SymbolData
from stock_analysis.backtest.label_series import symbol_label_codes
from stock_analysis.backtest.metrics_probability import brier_rows
from stock_analysis.backtest.softmax_fit import class_shares, fit_softmax
from stock_analysis.backtest.training import CLASSES, last_training_position, outside_locked
from stock_analysis.config.schema import LabelsConfig, MlTrendParams
from stock_analysis.core.adjustment.series import adjust_series
from stock_analysis.core.calendar import TradingCalendar
from stock_analysis.core.context import IndicatorProvider
from stock_analysis.core.linear_model import Calibration, LinearModel, ModelSchedule
from stock_analysis.core.ml_features import FEATURE_VERSION, FEATURES, feature_matrix

Span = tuple[date, date]
_NEUTRAL = Calibration(temperature=1.0)
_DIGITS = 8


@dataclass(frozen=True)
class TrainingTable:
    """Mẫu của một khung: vị trí phiên dự báo, đặc trưng và mã nhãn (theo `CLASSES`) đã biết."""

    positions: np.ndarray
    features: np.ndarray
    codes: np.ndarray


@dataclass(frozen=True)
class TrainingData:
    """`sessions` là mọi phiên từ đầu lịch sử; vị trí trong các bảng đếm theo đó."""

    sessions: tuple[date, ...]
    tables: dict[str, TrainingTable]


@dataclass(frozen=True)
class TrainingOutcome:
    """Không có `model` nghĩa là giữ bản cũ; `detail` là lý do."""

    model: LinearModel | None
    detail: str = ""


@dataclass(frozen=True)
class TrainedModels:
    """Kết quả huấn luyện của từng mốc và từng khung."""

    outcomes: dict[date, dict[str, TrainingOutcome]]

    @property
    def schedule(self) -> ModelSchedule:
        entries = []
        for cutoff in sorted(self.outcomes):
            found = self.outcomes[cutoff]
            models = {name: item.model for name, item in found.items() if item.model}
            entries.append((cutoff, models))
        return ModelSchedule(tuple(entries))

    def learned_at(self, days: Iterable[date]) -> dict[date, date]:
        """Mốc học muộn nhất của các mô hình đã tạo tín hiệu cho từng ngày."""
        schedule = self.schedule
        return {
            day: max(model.cutoff for model in models.values())
            for day in set(days)
            if (models := schedule.at(day))
        }


def training_data(
    data: Sequence[SymbolData],
    *,
    index_bars: pd.DataFrame,
    calendar: TradingCalendar,
    cutoff: date,
    history_start: date,
    labels: LabelsConfig,
    indicators: IndicatorProvider,
) -> TrainingData:
    """Đặc trưng và nhãn của mọi mã, chỉ từ dữ liệu đến `cutoff`."""
    index = index_bars[index_bars["date"] >= pd.Timestamp(history_start)]
    sessions: Sequence[date] = ()
    parts: dict[str, list[TrainingTable]] = {name: [] for name in labels.horizons}
    # Thứ tự mã cố định, để thứ tự nạp dữ liệu không đổi mô hình ở chữ số cuối.
    for item in sorted(data, key=lambda found: found.instrument.symbol):
        history = item.bars[item.bars["date"] >= pd.Timestamp(history_start)]
        history = history[history["date"] <= pd.Timestamp(cutoff)]
        if history.empty:
            continue
        series = symbol_label_codes(
            history,
            item.actions,
            symbol=item.instrument.symbol,
            cutoff=cutoff,
            history_start=history_start,
            labels=labels,
            indicators=indicators,
            calendar=calendar,
        )
        sessions = series.sessions
        adjusted = adjust_series(history, item.actions, as_of=cutoff)
        features = feature_matrix(adjusted, index)
        numbers = {day: number for number, day in enumerate(sessions)}
        positions = np.array([numbers.get(day, -1) for day in adjusted["date"].dt.date])
        usable = (positions >= 0) & np.isfinite(features).all(axis=1)
        for name, codes in series.codes.items():
            known = usable.copy()
            known[usable] = codes[positions[usable]] >= 0
            parts[name].append(
                TrainingTable(positions[known], features[known], codes[positions[known]])
            )
    tables = {
        name: TrainingTable(
            np.concatenate([part.positions for part in found]),
            np.concatenate([part.features for part in found]),
            np.concatenate([part.codes for part in found]),
        )
        for name, found in parts.items()
        if found
    }
    return TrainingData(tuple(sessions), tables)


def select_rows(
    table: TrainingTable,
    sessions: Sequence[date],
    *,
    cutoff: date,
    horizon_sessions: int,
    embargo: int,
    locked: Sequence[Span],
    calibration_sessions: int,
) -> tuple[np.ndarray, np.ndarray]:
    """Mẫu của phần huấn luyện và của phần hiệu chỉnh tại mốc `cutoff`.

    Chỉ lấy mẫu đã biết kết quả trước khoảng cách an toàn và không chạm cửa sổ khóa. Phần hiệu chỉnh
    là `calibration_sessions` phiên cuối; mẫu chưa biết nhãn trước phần đó thì không để huấn luyện.
    """
    position = list(sessions).index(cutoff)
    last = last_training_position(position, horizon_sessions=horizon_sessions, embargo=embargo)
    allowed = table.positions <= last
    days = np.array(sessions, dtype="datetime64[D]")
    chosen = table.positions[allowed]
    allowed[allowed] = outside_locked(
        days[chosen].tolist(), days[chosen + horizon_sessions].tolist(), locked
    )
    used = np.unique(table.positions[allowed])
    if len(used) <= calibration_sessions:
        return allowed, np.zeros(len(allowed), dtype=bool)
    first = used[-calibration_sessions]
    return (
        allowed & (table.positions + horizon_sessions < first),
        allowed & (table.positions >= first),
    )


def _brier(truth: np.ndarray, points: np.ndarray) -> float:
    return float(brier_rows(truth, points).mean())


def _numbers(values: np.ndarray) -> tuple[float, ...]:
    return tuple(round(float(value), _DIGITS) + 0.0 for value in values)


def fit_calibrated(
    features: np.ndarray,
    codes: np.ndarray,
    train: np.ndarray,
    calibration: np.ndarray,
    *,
    l2: float,
    max_iterations: int,
    min_class_samples: int,
    max_brier_excess: float,
) -> tuple[dict[str, object] | None, str]:
    """Khớp trên phần `train`, hiệu chỉnh trên phần `calibration`; trả các trường của `LinearModel`.

    Dùng chung cho `ml_trend` và meta-model. Không dùng được thì trả `None` kèm lý do.
    """
    counts = np.bincount(codes[train], minlength=len(CLASSES))
    if counts.min() < min_class_samples:
        return None, (
            f"Thiếu mẫu: lớp {CLASSES[int(counts.argmin())]} có {counts.min()} mẫu huấn luyện, "
            f"cần {min_class_samples}"
        )
    means, scales = features[train].mean(axis=0), features[train].std(axis=0)
    # Đặc trưng không đổi trên phần huấn luyện thì không mang thông tin.
    scales = np.where(scales > 1e-12, scales, 1.0)
    means, scales = means.round(_DIGITS), np.maximum(scales.round(_DIGITS), 10.0**-_DIGITS)
    fitted = fit_softmax(
        (features[train] - means) / scales, codes[train], l2=l2, max_iterations=max_iterations
    )
    if not fitted.converged:
        return None, fitted.detail
    intercepts, weights = fitted.intercepts.round(_DIGITS), fitted.coefficients.round(_DIGITS)

    truth = codes[calibration]
    raw = class_shares((features[calibration] - means) / scales @ weights.T + intercepts)
    found, _ = fit_calibration(raw, truth, min_samples=1)
    before, chosen, after = _brier(truth, raw), _NEUTRAL, _brier(truth, raw)
    if found is not None:
        # Bộ hiệu chỉnh tối ưu log-loss; nếu Brier lại kém đi thì không dùng.
        value = _brier(truth, calibrate_points(raw, found))
        if value <= before:
            chosen, after = found, value
    plain = _brier(truth, np.tile(counts / counts.sum(), (len(truth), 1)))
    # Xét số thô: phần này mô hình chưa thấy, còn bộ hiệu chỉnh thì đã khớp trên chính nó.
    if before > plain + max_brier_excess:
        return None, (
            f"Mô hình kém hơn đoán theo tần suất: Brier {before:.4f} so với {plain:.4f}, "
            f"được phép kém {max_brier_excess:g}"
        )
    return {
        "means": _numbers(means),
        "scales": _numbers(scales),
        "intercepts": _numbers(intercepts),
        "coefficients": tuple(_numbers(row) for row in weights),
        "calibration": chosen,
        "n_train": int(train.sum()),
        "n_calibration": len(truth),
        "metrics": {
            "brier": round(after, _DIGITS),
            "brier_raw": round(before, _DIGITS),
            "brier_climatology": round(plain, _DIGITS),
        },
    }, ""


def train_horizon(
    table: TrainingTable,
    sessions: Sequence[date],
    *,
    cutoff: date,
    horizon_sessions: int,
    embargo: int,
    locked: Sequence[Span],
    params: MlTrendParams,
    seed: int,
) -> TrainingOutcome:
    """Mô hình của một khung tại mốc `cutoff`, hoặc lý do không học được.

    Phép khớp không có bước ngẫu nhiên; `seed` được lưu để biết lần học thuộc cấu hình nào.
    """
    train, calibration = select_rows(
        table,
        sessions,
        cutoff=cutoff,
        horizon_sessions=horizon_sessions,
        embargo=embargo,
        locked=locked,
        calibration_sessions=params.calibration_sessions,
    )
    learned = np.unique(table.positions[train])
    if not calibration.any() or len(learned) < params.min_train_sessions:
        return TrainingOutcome(
            None,
            f"Thiếu mẫu: có {len(learned) if calibration.any() else 0} phiên huấn luyện, "
            f"cần {params.min_train_sessions}",
        )
    fields, detail = fit_calibrated(
        table.features,
        table.codes,
        train,
        calibration,
        l2=params.l2,
        max_iterations=params.max_iterations,
        min_class_samples=params.min_class_samples,
        max_brier_excess=params.max_brier_excess,
    )
    if fields is None:
        return TrainingOutcome(None, detail)
    checked = table.positions[calibration]
    return TrainingOutcome(
        LinearModel.model_validate(
            {
                **fields,
                "feature_version": FEATURE_VERSION,
                "features": FEATURES,
                "cutoff": cutoff,
                "trained": (sessions[learned[0]], sessions[learned[-1]]),
                "calibrated": (sessions[checked.min()], sessions[checked.max()]),
                "seed": seed,
                "params": params.model_dump(mode="json"),
            }
        )
    )


def train_models(
    data: TrainingData,
    cutoffs: Sequence[date],
    *,
    horizons: Mapping[str, int],
    embargo: int,
    locked: Sequence[Span],
    params: MlTrendParams,
    seed: int,
) -> TrainedModels:
    """Huấn luyện mọi khung tại mọi mốc. Mỗi mốc học độc lập với các mốc khác."""
    empty = TrainingTable(np.empty(0, dtype=np.int64), np.empty((0, len(FEATURES))), np.empty(0))
    return TrainedModels(
        {
            cutoff: {
                name: train_horizon(
                    data.tables.get(name, replace(empty)),
                    data.sessions,
                    cutoff=cutoff,
                    horizon_sessions=count,
                    embargo=embargo,
                    locked=locked,
                    params=params,
                    seed=seed,
                )
                for name, count in horizons.items()
            }
            for cutoff in sorted(set(cutoffs))
        }
    )
