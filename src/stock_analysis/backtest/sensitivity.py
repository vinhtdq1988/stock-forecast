"""Lưới độ nhạy tham số (FR-029, FR-030): kiểm lưới, đo từng điểm, độ ổn định và cảnh báo.

Mỗi điểm là một bộ tham số của **một** phương pháp. Nơi gọi chạy lại riêng phương pháp đó, gộp với
tín hiệu đã ghi của các phương pháp khác rồi đưa bảng dự báo của từng điểm vào đây. File này không
đọc kho, không ghi file.
"""

import itertools
import json
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd
from pydantic import BaseModel, ValidationError

from stock_analysis.config.schema import SensitivityConfig
from stock_analysis.core.errors import ConfigError

METRICS = ("balanced_accuracy", "brier", "hit_rate")
_LOWER_IS_BETTER = ("brier",)
_KEYS = {"analyzer", "params"}
_PROBS = {"UP": "p_up", "SIDEWAYS": "p_side", "DOWN": "p_down"}

Point = dict[str, Any]


@dataclass(frozen=True)
class Grid:
    """Lưới đã kiểm: phương pháp và các giá trị của từng tham số."""

    analyzer: str
    params: dict[str, list[Any]]


def _refuse_labels(names: Sequence[Any]) -> None:
    for name in map(str, names):
        if name == "k" or name == "labels" or name.startswith("labels."):
            raise ConfigError(
                f"Không đưa “{name}” vào lưới: đổi `k` hay mục `labels` là đổi định nghĩa nhãn, "
                "nên kết quả giữa các điểm không so được với nhau"
            )


def parse_grid(
    data: Any, *, analyzers: Mapping[str, tuple[type[BaseModel], Mapping[str, Any]]]
) -> Grid:
    """Kiểm lưới đọc từ file. `analyzers` là (`Params`, tham số hiện tại) của phương pháp đang bật.

    Mọi điểm được kiểm bằng `Params` ngay ở đây, trước khi chạy gì.
    """
    if not isinstance(data, Mapping):
        raise ConfigError("File lưới phải gồm `analyzer` và `params`")
    _refuse_labels(list(data))
    params = data.get("params")
    if isinstance(params, Mapping):
        _refuse_labels(list(params))
    extra = sorted(str(key) for key in set(data) - _KEYS)
    if extra:
        raise ConfigError(f"File lưới có khóa lạ: {', '.join(extra)}")
    name = data.get("analyzer")
    if not isinstance(name, str) or name not in analyzers:
        raise ConfigError(
            f"Phương pháp “{name}” không nằm trong các phương pháp đang đo: {', '.join(analyzers)}"
        )
    if not isinstance(params, Mapping) or not params:
        raise ConfigError("Lưới rỗng: `params` phải có ít nhất một tham số")
    model, current = analyzers[name]
    values: dict[str, list[Any]] = {}
    for key, found in params.items():
        if key not in model.model_fields:
            known = ", ".join(model.model_fields)
            raise ConfigError(f"“{key}” không phải tham số của {name}. Các tham số: {known}")
        if not isinstance(found, list) or not found:
            raise ConfigError(f"Lưới rỗng: “{key}” phải là danh sách có giá trị")
        texts = [json.dumps(value, sort_keys=True, default=str) for value in found]
        if len(set(texts)) != len(texts):
            raise ConfigError(f"“{key}” có giá trị trùng")
        values[str(key)] = list(found)
    grid = Grid(str(name), values)
    for point in grid_points(grid):
        try:
            model.model_validate({**current, **point})
        except ValidationError as error:
            reasons = "; ".join(detail["msg"] for detail in error.errors())
            raise ConfigError(f"Điểm lưới {point} không hợp lệ: {reasons}") from None
    return grid


def grid_points(grid: Grid) -> list[Point]:
    """Mọi tổ hợp giá trị, theo thứ tự khai báo."""
    names = list(grid.params)
    return [
        dict(zip(names, values, strict=True))
        for values in itertools.product(*(grid.params[name] for name in names))
    ]


def grid_specs(full_spec: str, grid: Grid, spec_of: Callable[[Point], str]) -> list[str]:
    """`model_spec_version` của cấu trúc hiện tại và của từng điểm, không trùng (FR-030)."""
    return list(dict.fromkeys([full_spec, *(spec_of(point) for point in grid_points(grid))]))


def score(rows: pd.DataFrame) -> dict[str, float | None]:
    """Ba chỉ số trên các dòng có nhãn thật; không tính được thì `None`."""
    known = rows[rows["actual"].isin(list(_PROBS))]
    if known.empty:
        return dict.fromkeys(METRICS)
    actual = known["actual"].to_numpy()
    label = known["label"].to_numpy()
    brier = sum(
        (known[column].to_numpy(dtype=float) - (actual == name)) ** 2
        for name, column in _PROBS.items()
    )
    recalls = [float((label[actual == c] == c).mean()) for c in _PROBS if (actual == c).any()]
    directed = label != "SIDEWAYS"
    return {
        "balanced_accuracy": float(np.mean(recalls)),
        "brier": float(np.mean(brier)),
        "hit_rate": float((label[directed] == actual[directed]).mean()) if directed.any() else None,
    }


def split_windows(window_ids: Sequence[str], oos_windows: int) -> tuple[list[str], list[str]]:
    """(trong mẫu, ngoài mẫu): các cửa sổ cuối là ngoài mẫu."""
    if len(window_ids) <= oos_windows:
        raise ConfigError(
            f"Độ nhạy cần nhiều hơn {oos_windows} cửa sổ (`sensitivity.oos_windows`), "
            f"đang có {len(window_ids)}"
        )
    return list(window_ids[:-oos_windows]), list(window_ids[-oos_windows:])


def _horizon_result(
    measured: list[dict[str, Any]],
    *,
    metric: str,
    config: SensitivityConfig,
    n_params: int,
    n_samples: int,
) -> dict[str, Any]:
    sign = -1.0 if metric in _LOWER_IS_BETTER else 1.0
    values = [item["in_sample"][metric] for item in measured]
    signed = [sign * value for value in values if value is not None]
    warnings: list[str] = []
    best: dict[str, Any] | None = None
    share: float | None = None
    if signed:
        top = max(signed)
        best = next(
            item
            for item, value in zip(measured, values, strict=True)
            if value is not None and sign * value == top
        )
        close = sum(1 for value in signed if value >= top - config.stable_band - 1e-12)
        share = close / len(measured)
        if share < config.min_stable_share:
            warnings.append(
                f"đỉnh nhọn: chỉ {share:.0%} số điểm gần điểm tốt nhất "
                f"(tối thiểu {config.min_stable_share:.0%})"
            )
        outside = best["out_of_sample"][metric]
        if outside is None:
            warnings.append("không tính được chỉ số ngoài mẫu của điểm tốt nhất")
        elif (gap := top - sign * outside) > config.max_is_oos_gap:
            warnings.append(f"trong mẫu hơn hẳn ngoài mẫu (chênh {gap:.3f})")
    else:
        warnings.append("không tính được chỉ số trong mẫu")
    if not n_samples or n_params / n_samples > config.max_param_ratio:
        warnings.append(f"số tham số ({n_params}) quá lớn so với số mẫu ({n_samples})")
    return {
        "points": measured,
        "best": None if best is None else best["params"],
        "stable_share": share,
        "warnings": warnings,
    }


def evaluate_grid(
    points: Sequence[tuple[Point, pd.DataFrame]],
    *,
    in_sample: Sequence[str],
    out_of_sample: Sequence[str],
    metric: str,
    config: SensitivityConfig,
) -> dict[str, dict[str, Any]]:
    """Kết quả theo khung. `points` là (tham số, bảng dự báo có `actual` của điểm đó).

    Điểm tốt nhất được chọn chỉ bằng dữ liệu trong mẫu. Số mẫu là số ngày trong mẫu có nhãn.
    """
    if not points:
        raise ConfigError("Lưới rỗng")
    results: dict[str, dict[str, Any]] = {}
    for horizon in sorted(set(points[0][1]["horizon"])):
        measured = []
        samples = 0
        for params, frame in points:
            rows = frame[frame["horizon"] == horizon]
            inside = rows[rows["window_id"].isin(in_sample)]
            measured.append(
                {
                    "params": params,
                    "in_sample": score(inside),
                    "out_of_sample": score(rows[rows["window_id"].isin(out_of_sample)]),
                }
            )
            labelled = inside[inside["actual"].isin(list(_PROBS))]
            samples = (
                labelled["as_of_date"].nunique() if "as_of_date" in labelled else len(labelled)
            )
        results[str(horizon)] = _horizon_result(
            measured,
            metric=metric,
            config=config,
            n_params=len(points[0][0]),
            n_samples=samples,
        )
    return results
