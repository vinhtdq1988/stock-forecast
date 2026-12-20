"""Tính chỉ báo qua sổ đăng ký, để test dùng đúng đường mà chương trình dùng."""

from typing import Any

import numpy as np
import pandas as pd

from stock_analysis.cli.composition import load_builtin_plugins
from stock_analysis.registry import BoundIndicator, default_registry

load_builtin_plugins()


def compute(indicator_id: str, bars: pd.DataFrame, **params: Any) -> pd.DataFrame:
    bound = default_registry.create("indicator", indicator_id, params)
    assert isinstance(bound, BoundIndicator)
    return bound.compute(bars)


def arrays(bars: pd.DataFrame) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """`high`, `low`, `close`, `volume` dạng số thực, cho TA-Lib."""
    high, low, close, volume = (
        bars[name].to_numpy(dtype="float64") for name in ("high", "low", "close", "volume")
    )
    return high, low, close, volume


def assert_matches(actual: pd.Series, expected: np.ndarray, *, start: int) -> None:
    """Từ dòng `start`, hai chuỗi trùng nhau; trước đó `actual` là `NaN`."""
    values = actual.to_numpy(dtype="float64")
    assert np.isnan(values[:start]).all()
    assert not np.isnan(values[start:]).any()
    np.testing.assert_allclose(values[start:], expected[start:], rtol=1e-8, atol=1e-6)
