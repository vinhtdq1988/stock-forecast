"""Mô hình phân loại ba lớp đã học: kiểu lưu trữ, hàm dự báo và yếu tố đóng góp (spec 003, FR-007).

Mô hình là hồi quy logistic, lưu dạng JSON cùng trạng thái học nên được duyệt, khôi phục và sao lưu
như trọng số. File này chỉ dùng mô hình; việc học nằm ở `backtest/ml_training.py`.
"""

import math
from bisect import bisect_right
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from typing import Annotated, Any, Self

from pydantic import Field, model_validator

from stock_analysis.core.ml_features import FEATURE_VERSION, FEATURES
from stock_analysis.core.models import Model

# Xác suất nhỏ hơn mức này được nâng lên trước khi lấy log.
MIN_PROBABILITY = 1e-6

_Finite = Annotated[float, Field(allow_inf_nan=False)]
_Positive = Annotated[float, Field(gt=0, allow_inf_nan=False)]
_Row = tuple[_Finite, ...]
Points = tuple[float, float, float]


class Calibration(Model):
    """Bộ hiệu chỉnh `softmax(log p / temperature + b)`; độ lệch của lớp đi ngang luôn bằng 0."""

    temperature: _Positive
    bias_up: _Finite = 0.0
    bias_down: _Finite = 0.0


def _softmax(scores: Sequence[float]) -> Points:
    top = max(scores)  # trừ đi điểm lớn nhất để số mũ không tràn
    up, side, down = (math.exp(score - top) for score in scores)
    total = up + side + down
    return up / total, side / total, down / total


def apply_calibration(points: Points, calibration: Calibration) -> Points:
    """Hiệu chỉnh vector (tăng, đi ngang, giảm). Nhiệt độ 1 và độ lệch 0 thì giữ nguyên đầu vào."""
    if (calibration.temperature, calibration.bias_up, calibration.bias_down) == (1.0, 0.0, 0.0):
        return points
    biases = (calibration.bias_up, 0.0, calibration.bias_down)
    return _softmax(
        [
            math.log(max(point, MIN_PROBABILITY)) / calibration.temperature + bias
            for point, bias in zip(points, biases, strict=True)
        ]
    )


class LinearModel(Model):
    """Mô hình logistic của một khung, dùng chung cho mọi mã.

    `intercepts` và `coefficients` theo thứ tự (tăng, đi ngang, giảm). `trained` và `calibrated` là
    ngày dự báo đầu và cuối của phần huấn luyện và phần hiệu chỉnh. `cutoff` là mốc học.
    """

    feature_version: str = Field(min_length=1)
    features: tuple[str, ...] = Field(min_length=1)
    means: _Row
    scales: tuple[_Positive, ...]
    intercepts: tuple[_Finite, _Finite, _Finite]
    coefficients: tuple[_Row, _Row, _Row]
    calibration: Calibration
    cutoff: date
    trained: tuple[date, date]
    calibrated: tuple[date, date]
    n_train: int = Field(ge=1)
    n_calibration: int = Field(ge=1)
    seed: int
    params: dict[str, Any] = Field(default_factory=dict)
    metrics: dict[str, _Finite] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _same_length(self) -> Self:
        lengths = {len(row) for row in (self.means, self.scales, *self.coefficients)}
        if lengths != {len(self.features)}:
            raise ValueError("số hệ số không khớp số đặc trưng")
        return self


def _standardized(
    model: LinearModel, values: Sequence[float], version: str, names: Sequence[str]
) -> list[float]:
    if model.feature_version != version or tuple(names) != model.features:
        raise ValueError(
            f"Mô hình học bằng bộ đặc trưng phiên bản {model.feature_version}, "
            f"khác bộ đang dùng (phiên bản {version}); hãy học lại"
        )
    return [
        (value - mean) / scale
        for value, mean, scale in zip(values, model.means, model.scales, strict=True)
    ]


def predict(
    model: LinearModel,
    values: Sequence[float],
    *,
    version: str = FEATURE_VERSION,
    names: Sequence[str] = FEATURES,
) -> Points:
    """Xác suất (tăng, đi ngang, giảm) đã hiệu chỉnh. Khác bộ đặc trưng thì báo `ValueError`."""
    row = _standardized(model, values, version, names)
    scores = [
        intercept + sum(weight * value for weight, value in zip(weights, row, strict=True))
        for intercept, weights in zip(model.intercepts, model.coefficients, strict=True)
    ]
    return apply_calibration(_softmax(scores), model.calibration)


def contributions(
    model: LinearModel,
    values: Sequence[float],
    chosen: int,
    *,
    version: str = FEATURE_VERSION,
    names: Sequence[str] = FEATURES,
) -> list[tuple[str, float]]:
    """Mỗi đặc trưng đẩy điểm của lớp `chosen` lên bao nhiêu so với trung bình ba lớp.

    Xếp theo độ lớn giảm dần; số âm là đặc trưng nói ngược lại.
    """
    row = _standardized(model, values, version, names)
    found = []
    for position, name in enumerate(model.features):
        weights = [line[position] for line in model.coefficients]
        found.append((name, row[position] * (weights[chosen] - sum(weights) / len(weights))))
    return sorted(found, key=lambda item: (-abs(item[1]), item[0]))


@dataclass(frozen=True)
class ModelSchedule:
    """Mô hình học được tại từng mốc, cũ nhất trước. Mốc không học được khung nào thì thiếu khung
    đó, và khung đó dùng tiếp bản của mốc trước."""

    entries: tuple[tuple[date, Mapping[str, LinearModel]], ...] = ()

    def at(self, day: date) -> dict[str, LinearModel]:
        """Mô hình của từng khung dùng cho ngày `day`: bản mới nhất có mốc học không sau ngày đó."""
        found: dict[str, LinearModel] = {}
        for _, models in self.entries[: bisect_right([entry[0] for entry in self.entries], day)]:
            found.update(models)
        return found
