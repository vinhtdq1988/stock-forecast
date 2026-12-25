"""Đặc trưng thống kê: giá trị tham chiếu tính tay hoặc bằng `numpy` độc lập (F4.06)."""

import math

import numpy as np
import pandas as pd
import pytest

from stock_analysis.indicators.engine import IndicatorEngine
from tests.helpers.indicators import load_builtin_plugins

load_builtin_plugins()


def compute(name: str, close: list[float] | np.ndarray, **params: int) -> pd.DataFrame:
    values = np.asarray(close, dtype=float)
    bars = pd.DataFrame(
        {
            "date": pd.bdate_range("2020-01-01", periods=len(values)),
            "open": values,
            "high": values,
            "low": values,
            "close": values,
            "volume": np.ones(len(values)),
        }
    )
    return IndicatorEngine().compute("X", name, bars, **params)


def test_log_return() -> None:
    found = compute("log_return", [100, 110, 99])["log_return"]

    assert math.isnan(found.iloc[0])
    assert found.iloc[1] == pytest.approx(math.log(1.1))
    assert found.iloc[2] == pytest.approx(math.log(0.9))


def test_zscore_uses_the_sample_deviation() -> None:
    found = compute("zscore", [1, 2, 3, 4], window=3)["zscore"]

    assert found.iloc[:2].isna().all()
    assert found.iloc[2] == pytest.approx(1.0)
    assert found.iloc[3] == pytest.approx(1.0)


def test_linreg_on_a_small_series() -> None:
    # x = -1, 0, 1; y = 1, 2, 4: độ dốc 1,5; SSE = 1/6; SST = 14/3.
    row = compute("linreg", [1, 2, 4], window=3).iloc[-1]

    assert row["slope"] == pytest.approx(1.5)
    assert row["r2"] == pytest.approx(1 - (1 / 6) / (14 / 3))
    assert row["t"] == pytest.approx(1.5 / math.sqrt((1 / 6) / 2))


def test_moments_and_autocorrelation_match_hand_formulas() -> None:
    returns = [0.01, 0.02, -0.03, 0.04]
    close = 100 * np.exp(np.cumsum([0.0, *returns]))
    mean = sum(returns) / 4
    centred = [value - mean for value in returns]
    m2, m3, m4 = (sum(value**k for value in centred) / 4 for k in (2, 3, 4))

    row = compute("moments", close, window=4).iloc[-1]
    lag = compute("acf", close, window=4, lag=1)["acf"].iloc[-1]

    assert row["skew"] == pytest.approx(m3 / m2**1.5)
    assert row["kurtosis"] == pytest.approx(m4 / m2**2 - 3)
    expected = sum(centred[i] * centred[i - 1] for i in range(1, 4)) / sum(v * v for v in centred)
    assert lag == pytest.approx(expected)


def test_ewma_vol_with_halflife_one() -> None:
    close = 100 * np.exp(np.cumsum([0.0, 0.02, 0.04]))

    found = compute("ewma_vol", close, halflife=1)["ewma_vol"]

    assert found.iloc[1] == pytest.approx(0.02)
    assert found.iloc[2] == pytest.approx(math.sqrt(0.0004 + 0.5 * (0.0016 - 0.0004)))


def test_ewma_vol_loses_half_of_the_weight_after_one_halflife() -> None:
    # Lợi suất 0,02 rồi 0 hai phiên: sau đúng một chu kỳ bán rã, phương sai còn một nửa.
    close = 100 * np.exp([0.0, 0.02, 0.02, 0.02])

    found = compute("ewma_vol", close, halflife=2)["ewma_vol"]

    assert found.iloc[3] == pytest.approx(math.sqrt(0.0004 / 2))


def test_nothing_before_enough_sessions() -> None:
    close = np.linspace(100, 110, 30)

    assert compute("moments", close, window=60)["skew"].isna().all()
    assert compute("hurst", close, window=100)["hurst"].isna().all()


@pytest.mark.parametrize(
    ("persistence", "low", "high"), [(0.0, 0.42, 0.68), (0.8, 0.65, 1.1), (-0.8, 0.0, 0.45)]
)
def test_hurst_separates_persistence_from_reversion(
    persistence: float, low: float, high: float
) -> None:
    noise = np.random.default_rng(5).normal(0, 0.01, 1001)
    returns = np.zeros(1000)
    for i in range(1000):
        previous = returns[i - 1] if i else 0.0
        returns[i] = persistence * previous + noise[i]
    close = 100 * np.exp(np.cumsum(returns))

    found = compute("hurst", close, window=512)["hurst"].iloc[-1]

    assert low < found < high
