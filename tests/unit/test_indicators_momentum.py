"""Chỉ báo động lượng so với TA-Lib, miền giá trị và chuỗi giá không đổi."""

import pandas as pd
import pytest
import talib

from tests.helpers.bars import constant_price, falling, rising, sideways, squeeze_breakout
from tests.helpers.indicators import arrays, assert_matches, compute

SERIES = {
    "squeeze": lambda: squeeze_breakout(300, after=20),
    "sideways": lambda: sideways(300),
    "falling": lambda: falling(300),
}


@pytest.fixture(params=SERIES)
def bars(request: pytest.FixtureRequest) -> pd.DataFrame:
    return SERIES[request.param]()


def test_rsi(bars: pd.DataFrame) -> None:
    expected = talib.RSI(arrays(bars)[2], 14)

    assert_matches(compute("rsi", bars)["rsi"], expected, start=14)


def test_stochastic(bars: pd.DataFrame) -> None:
    high, low, close, _ = arrays(bars)
    k, d = talib.STOCH(high, low, close, 14, 3, talib.MA_Type.SMA, 3, talib.MA_Type.SMA)

    result = compute("stochastic", bars)

    assert_matches(result["k"], k, start=17)
    assert_matches(result["d"], d, start=17)


def test_roc_cci_and_williams_r(bars: pd.DataFrame) -> None:
    high, low, close, _ = arrays(bars)

    assert_matches(compute("roc", bars)["roc"], talib.ROC(close, 10), start=10)
    assert_matches(compute("cci", bars)["cci"], talib.CCI(high, low, close, 20), start=19)
    expected = talib.WILLR(high, low, close, 14)
    assert_matches(compute("williams_r", bars)["williams_r"], expected, start=13)


def test_values_stay_in_their_range(bars: pd.DataFrame) -> None:
    rsi = compute("rsi", bars)["rsi"].dropna()
    stochastic = compute("stochastic", bars).dropna()
    williams = compute("williams_r", bars)["williams_r"].dropna()

    assert rsi.between(0, 100).all()
    assert stochastic["k"].between(-1e-9, 100 + 1e-9).all()
    assert stochastic["d"].between(-1e-9, 100 + 1e-9).all()
    assert williams.between(-100, 0).all()


@pytest.mark.parametrize(
    ("indicator_id", "column", "neutral"),
    [
        ("rsi", "rsi", 50.0),
        ("stochastic", "k", 50.0),
        ("williams_r", "williams_r", -50.0),
        ("cci", "cci", 0.0),
        ("roc", "roc", 0.0),
    ],
)
def test_a_constant_price_gives_the_neutral_value(
    indicator_id: str, column: str, neutral: float
) -> None:
    result = compute(indicator_id, constant_price(60))

    assert result[column].iloc[-1] == pytest.approx(neutral)


def test_rsi_is_100_when_the_price_only_rises() -> None:
    assert compute("rsi", rising(60))["rsi"].iloc[-1] == pytest.approx(100.0)
