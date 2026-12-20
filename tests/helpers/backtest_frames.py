"""Bảng dự báo backtest dựng sẵn cho test chỉ số và báo cáo."""

from datetime import date

import numpy as np
import pandas as pd

from stock_analysis.backtest.engine import COLUMNS
from stock_analysis.backtest.windows import EvaluationWindow
from stock_analysis.config.schema import BootstrapConfig

BASELINES = ("random", "majority", "persistence", "buy_hold", "climatology")
BOOTSTRAP = BootstrapConfig(samples=300, block_multiple=4, confidence=0.95)
WINDOWS = [
    EvaluationWindow("2019H2", date(2019, 7, 1), date(2019, 12, 31), 40, "reusable"),
    EvaluationWindow("2020H1", date(2020, 1, 1), date(2020, 6, 30), 40, "reusable"),
]
DAYS = [
    *(d.date() for d in pd.bdate_range("2019-11-04", periods=40)),
    *(d.date() for d in pd.bdate_range("2020-01-06", periods=40)),
]
POINTS = {"UP": (0.6, 0.2, 0.2), "SIDEWAYS": (0.2, 0.6, 0.2), "DOWN": (0.2, 0.2, 0.6)}
CLASSES = ("UP", "SIDEWAYS", "DOWN")


def forecasts(
    symbols: tuple[str, ...] = ("AAA", "BBB"), *, hit: float = 0.8, seed: int = 3
) -> pd.DataFrame:
    """Mô hình đúng khoảng `hit` số lần; ba ngày cuối của mỗi cửa sổ không có nhãn."""
    rows = []
    for symbol in symbols:
        # Cùng seed cho mọi mã: hai mã giống hệt nhau.
        generator = np.random.default_rng(seed)
        for number, day in enumerate(DAYS):
            truth = CLASSES[generator.integers(0, 3)]
            label = truth if generator.random() < hit else CLASSES[generator.integers(0, 3)]
            up, side, down = POINTS[label]
            rows.append(
                {
                    "symbol": symbol,
                    "horizon": "h5",
                    "as_of_date": day,
                    "window_id": "2019H2" if day.year == 2019 else "2020H1",
                    "p_up": up,
                    "p_side": side,
                    "p_down": down,
                    "label": label,
                    "uncertain": number % 4 == 0,
                    "confidence": 0.4 if number % 4 == 0 else 0.6,
                    "agreement": 1.0,
                    "ref_close": 1.0,
                    "thr": 0.02,
                    "actual": None if number % 40 >= 37 else truth,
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
