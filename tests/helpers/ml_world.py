"""Dữ liệu mẫu cho học máy: bảng học có tín hiệu cài sẵn, bản xáo nhãn và chuỗi giá (spec 003, US2).

Bảng học sinh thẳng từ hệ số biết trước, không qua giá, nên biết chắc đáp án đúng. Chuỗi giá có hai
loại: theo từng đợt xu hướng dài (đoán được) và bước ngẫu nhiên (không đoán được).
"""

from dataclasses import replace
from datetime import date
from typing import Any

import numpy as np
import pandas as pd

from stock_analysis.backtest.ml_training import TrainingData, TrainingOutcome, TrainingTable
from stock_analysis.backtest.ml_training import train_horizon as train
from stock_analysis.config.schema import MlTrendParams
from stock_analysis.core.linear_model import LinearModel
from stock_analysis.core.ml_features import FEATURES

SESSIONS = [day.date() for day in pd.bdate_range("2019-01-01", periods=900)]
HORIZON = 5
EMBARGO = 5
CUTOFF = 700
PARAMS = MlTrendParams(calibration_sessions=100, min_train_sessions=200)


def learning_table(
    days: int = 890, *, symbols: int = 3, strength: float = 1.5, seed: int = 1
) -> TrainingTable:
    """Đặc trưng đầu tiên đẩy về lớp tăng, đặc trưng thứ hai đẩy về lớp giảm; còn lại là nhiễu."""
    rng = np.random.default_rng(seed)
    count = days * symbols
    features = rng.normal(size=(count, len(FEATURES)))
    scores = np.zeros((count, 3))
    scores[:, 0] = strength * features[:, 0]
    scores[:, 2] = strength * features[:, 1]
    # Mẹo Gumbel: cộng nhiễu rồi lấy lớn nhất là rút đúng theo softmax của `scores`.
    codes = (scores + rng.gumbel(size=scores.shape)).argmax(axis=1)
    return TrainingTable(
        positions=np.tile(np.arange(days), symbols),
        features=features,
        codes=codes.astype(np.int64),
    )


def shuffled(table: TrainingTable, seed: int = 9) -> TrainingTable:
    """Cùng đặc trưng, nhãn bị xáo ngẫu nhiên nên không còn gì để học."""
    return replace(table, codes=np.random.default_rng(seed).permutation(table.codes))


def training_data(table: TrainingTable) -> TrainingData:
    return TrainingData(sessions=tuple(SESSIONS), tables={"h5": table})


def train_at(table: TrainingTable, cutoff: int = CUTOFF, **changes: Any) -> TrainingOutcome:
    """Huấn luyện khung h5 tại phiên thứ `cutoff`."""
    values: dict[str, Any] = {
        "cutoff": SESSIONS[cutoff],
        "horizon_sessions": HORIZON,
        "embargo": EMBARGO,
        "locked": (),
        "params": PARAMS,
        "seed": 7,
    }
    return train(table, SESSIONS, **{**values, **changes})


def model(cutoff: date = date(2019, 12, 31), **changes: Any) -> LinearModel:
    """Mô hình cố định: đặc trưng đầu tiên đẩy về tăng, các đặc trưng khác không có tác dụng."""
    zeros = [0.0] * (len(FEATURES) - 1)
    values: dict[str, Any] = {
        "feature_version": "1",
        "features": FEATURES,
        "means": (0.0,) * len(FEATURES),
        "scales": (0.05,) * len(FEATURES),
        "intercepts": (0.1, 0.0, -0.1),
        "coefficients": ((1.0, *zeros), (0.0, *zeros), (-1.0, *zeros)),
        "calibration": {"temperature": 1.0},
        "cutoff": cutoff,
        "trained": (date(2018, 1, 1), date(2018, 12, 31)),
        "calibrated": (date(2019, 2, 1), date(2019, 11, 30)),
        "n_train": 1000,
        "n_calibration": 500,
        "seed": 7,
    }
    return LinearModel(**{**values, **changes})


def price_bars(days: list[date], seed: int, *, predictable: bool) -> pd.DataFrame:
    """Giá giả. `predictable`: mỗi đợt xu hướng kéo dài 80 phiên nên đà giá nói trước được nhãn."""
    rng = np.random.default_rng(seed)
    count = len(days)
    runs = rng.choice([-0.012, 0.012], size=count // 80 + 1) if predictable else np.zeros(count)
    drift = np.repeat(runs, 80)[:count]
    close = 20_000.0 * np.exp(np.cumsum(drift + rng.normal(0, 0.01, count)))
    open_ = np.concatenate([close[:1], close[:-1]])
    return pd.DataFrame(
        {
            "date": pd.to_datetime(pd.Series(days)),
            "open": open_,
            "high": np.maximum(open_, close) * 1.003,
            "low": np.minimum(open_, close) * 0.997,
            "close": close,
            "volume": (1_000_000 * rng.uniform(0.7, 1.3, count)).astype(np.int64),
        }
    )
