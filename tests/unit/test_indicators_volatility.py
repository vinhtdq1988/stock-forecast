"""Bollinger, ATR so với TA-Lib; độ lệch chuẩn, Keltner, Donchian so với tính tay."""

import math
import statistics

import numpy as np
import pandas as pd
import pytest
import talib

from tests.helpers.bars import constant_price, rising, sideways, squeeze_breakout
from tests.helpers.indicators import arrays, assert_matches, compute

SERIES = {
    "squeeze": lambda: squeeze_breakout(300, after=20),
    "sideways": lambda: sideways(300),
    "rising": lambda: rising(300),
}


@pytest.fixture(params=SERIES)
def bars(request: pytest.FixtureRequest) -> pd.DataFrame:
    return SERIES[request.param]()


def small() -> pd.DataFrame:
    close = [100.0, 102.0, 101.0, 105.0, 104.0]
    return pd.DataFrame(
        {
            "open": close,
            "high": [value + 1 for value in close],
            "low": [value - 2 for value in close],
            "close": close,
            "volume": [10, 20, 30, 40, 50],
        }
    )


def test_bollinger(bars: pd.DataFrame) -> None:
    upper, middle, lower = talib.BBANDS(arrays(bars)[2], 20, 2, 2, talib.MA_Type.SMA)

    result = compute("bollinger", bars)

    assert_matches(result["upper"], upper, start=19)
    assert_matches(result["middle"], middle, start=19)
    assert_matches(result["lower"], lower, start=19)
    assert_matches(result["bandwidth"], (upper - lower) / middle, start=19)
    assert_matches(result["pct_b"], (arrays(bars)[2] - lower) / (upper - lower), start=19)


def test_atr(bars: pd.DataFrame) -> None:
    high, low, close, _ = arrays(bars)

    assert_matches(compute("atr", bars)["atr"], talib.ATR(high, low, close, 14), start=14)


def test_annualised_return_deviation_by_hand() -> None:
    close = small()["close"].tolist()
    returns = [close[i] / close[i - 1] - 1 for i in range(2, 5)]

    result = compute("volatility", small(), n=3)["volatility"]

    assert result.iloc[:3].isna().all()
    assert result.iloc[-1] == pytest.approx(statistics.stdev(returns) * math.sqrt(252))


def test_keltner_is_the_ema_plus_and_minus_atr(bars: pd.DataFrame) -> None:
    high, low, close, _ = arrays(bars)
    middle = talib.EMA(close, 20)
    width = 2 * talib.ATR(high, low, close, 20)

    result = compute("keltner", bars)

    assert_matches(result["middle"], middle, start=20)
    assert_matches(result["upper"], middle + width, start=20)
    assert_matches(result["lower"], middle - width, start=20)


def test_donchian_by_hand() -> None:
    result = compute("donchian", small(), n=3)

    assert result["upper"].tolist()[2:] == [103.0, 106.0, 106.0]
    assert result["lower"].tolist()[2:] == [98.0, 99.0, 99.0]
    # Biến thể đến phiên trước (t − 1), dùng để xét phá vỡ.
    assert np.isnan(result["upper_prev"].iloc[2])
    assert result["upper_prev"].tolist()[3:] == [103.0, 106.0]
    assert result["lower_prev"].tolist()[3:] == [98.0, 99.0]


def test_a_constant_price_does_not_divide_by_zero() -> None:
    result = compute("bollinger", constant_price(60))

    assert result["bandwidth"].iloc[-1] == 0.0
    assert result["pct_b"].iloc[-1] == 0.5
    assert compute("atr", constant_price(60))["atr"].iloc[-1] == 0.0
