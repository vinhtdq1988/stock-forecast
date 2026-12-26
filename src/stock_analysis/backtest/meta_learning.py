"""Học meta-model từ tín hiệu ngoài mẫu (spec 003, FR-010).

Nơi gọi (`backtest/refit.py`) đã chọn mẫu: nhãn đã biết tại mốc học, không chạm cửa sổ khóa. Phần
cuối của mẫu dành cho hiệu chỉnh; mẫu chưa đáo hạn trước phần đó bị bỏ. Mô hình chỉ phụ thuộc mẫu,
tham số và seed, không phụ thuộc bản học trước.
"""

from collections.abc import Mapping, Sequence
from datetime import date

import numpy as np
import pandas as pd

from stock_analysis.aggregators.meta_model import (
    META_FEATURE_VERSION,
    MetaModelParams,
    meta_names,
    meta_row,
)
from stock_analysis.backtest.ablation import Key
from stock_analysis.backtest.ml_training import TrainingOutcome, fit_calibrated
from stock_analysis.core.linear_model import LinearModel
from stock_analysis.core.models import Signal
from stock_analysis.core.regime import RegimeHistory


def require_out_of_sample(days: Sequence[date], learned_at: Mapping[date, date]) -> None:
    """Từ chối tín hiệu trong mẫu: mô hình tạo ra tín hiệu phải được khóa không sau ngày đó.

    `learned_at` là mốc học của mô hình đã tạo tín hiệu từng ngày; ngày không dùng mô hình thì không
    có trong bảng.
    """
    bad = sorted(day for day in set(days) if day in learned_at and learned_at[day] > day)
    if bad:
        raise ValueError(
            f"Tín hiệu ngày {bad[0]} do mô hình học ở mốc {learned_at[bad[0]]} tạo ra, là tín hiệu "
            "trong mẫu; không được dùng để học cách tổng hợp"
        )


def train_meta(
    rows: pd.DataFrame,
    truth: np.ndarray,
    replayed: Mapping[Key, Sequence[Signal]],
    *,
    analyzers: Sequence[str],
    regimes: RegimeHistory | None,
    cutoff: date,
    params: MetaModelParams,
    seed: int,
) -> TrainingOutcome:
    """Mô hình của một khung. `rows` có `symbol`, `horizon`, `as_of_date`, `target_date`, đã xếp
    theo ngày; `truth` là mã nhãn theo `CLASSES`."""
    days = np.array(rows["as_of_date"].tolist(), dtype="datetime64[D]")
    targets = np.array(rows["target_date"].tolist(), dtype="datetime64[D]")
    used = np.unique(days)
    enough = len(used) > params.calibration_sessions
    first = used[-params.calibration_sessions] if enough else None
    train = targets < first if enough else np.zeros(len(days), dtype=bool)
    learned = np.unique(days[train])
    if len(learned) < params.min_train_sessions:
        return TrainingOutcome(
            None,
            f"Thiếu mẫu: có {len(learned)} phiên huấn luyện, cần {params.min_train_sessions}",
        )
    calibration = days >= first
    names = sorted(analyzers)
    features = np.array(
        [
            meta_row(
                replayed.get((str(symbol), str(horizon), day), ()),
                names,
                None if regimes is None else regimes.at(day),
            )
            for symbol, horizon, day in zip(
                rows["symbol"], rows["horizon"], rows["as_of_date"], strict=True
            )
        ]
    )
    fields, detail = fit_calibrated(
        features,
        truth,
        train,
        calibration,
        l2=params.l2,
        max_iterations=params.max_iterations,
        min_class_samples=params.min_class_samples,
        max_brier_excess=params.max_brier_excess,
    )
    if fields is None:
        return TrainingOutcome(None, detail)
    return TrainingOutcome(
        LinearModel.model_validate(
            {
                **fields,
                "feature_version": META_FEATURE_VERSION,
                "features": meta_names(names),
                "cutoff": cutoff,
                "trained": (learned[0].item(), learned[-1].item()),
                "calibrated": (first.item(), used[-1].item()) if first is not None else None,
                "seed": seed,
                "params": params.model_dump(mode="json"),
            }
        )
    )
