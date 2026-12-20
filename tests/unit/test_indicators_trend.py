"""Chỉ báo xu hướng so với TA-Lib; Ichimoku so với tính tay."""

import pandas as pd
import pytest
import talib

from tests.helpers.bars import constant_price, falling, rising, squeeze_breakout
from tests.helpers.indicators import arrays, assert_matches, compute

SERIES = {
    "squeeze": lambda: squeeze_breakout(300, after=20),
    "rising": lambda: rising(300),
    "falling": lambda: falling(300),
}


@pytest.fixture(params=SERIES)
def bars(request: pytest.FixtureRequest) -> pd.DataFrame:
    return SERIES[request.param]()


@pytest.mark.parametrize("n", [10, 50])
def test_sma_and_ema(bars: pd.DataFrame, n: int) -> None:
    close = arrays(bars)[2]

    assert_matches(compute("sma", bars, n=n)["sma"], talib.SMA(close, n), start=n - 1)
    assert_matches(compute("ema", bars, n=n)["ema"], talib.EMA(close, n), start=n - 1)


def test_macd(bars: pd.DataFrame) -> None:
    result = compute("macd", bars)
    line, signal, histogram = talib.MACD(arrays(bars)[2], 12, 26, 9)

    assert_matches(result["macd"], line, start=33)
    assert_matches(result["signal"], signal, start=33)
    assert_matches(result["histogram"], histogram, start=33)


def test_adx_and_dmi(bars: pd.DataFrame) -> None:
    high, low, close, _ = arrays(bars)

    result = compute("adx", bars)

    assert_matches(result["adx"], talib.ADX(high, low, close, 14), start=27)
    assert_matches(result["plus_di"], talib.PLUS_DI(high, low, close, 14), start=27)
    assert_matches(result["minus_di"], talib.MINUS_DI(high, low, close, 14), start=27)


def test_parabolic_sar(bars: pd.DataFrame) -> None:
    high, low, _, _ = arrays(bars)

    result = compute("sar", bars)

    assert_matches(result["sar"], talib.SAR(high, low, 0.02, 0.2), start=1)
    assert set(result["direction"].dropna()) <= {1.0, -1.0}


def test_sar_direction_says_which_side_of_the_price_it_is_on() -> None:
    bars = rising(100)

    result = compute("sar", bars)

    assert result["direction"].iloc[-1] == 1
    assert result["sar"].iloc[-1] < bars["low"].iloc[-1]


def test_ichimoku_by_hand() -> None:
    days = 60
    index = pd.bdate_range("2024-01-01", periods=days, name="date")
    high = pd.Series(range(101, 101 + days), index=index, dtype="float64")
    bars = pd.DataFrame(
        {"open": high - 1, "high": high, "low": high - 2, "close": high - 1, "volume": 1000}
    )

    result = compute("ichimoku", bars)

    # Dòng cuối (thứ 60): high 160. Tenkan 9 phiên: (160 + 150) / 2.
    last = result.iloc[-1]
    assert last["tenkan"] == pytest.approx(155.0)
    # Kijun 26 phiên: low nhỏ nhất là 135 - 2 = 133.
    assert last["kijun"] == pytest.approx((160 + 133) / 2)
    assert last["senkou_a"] == pytest.approx((155.0 + 146.5) / 2)
    # Senkou B 52 phiên: low nhỏ nhất là 109 - 2 = 107.
    assert last["senkou_b"] == pytest.approx((160 + 107) / 2)
    # Mây không dịch về tương lai: mọi cột dùng đúng dữ liệu đến dòng đó.
    assert result.iloc[:51].isna().all().all()
    assert result.iloc[51].notna().all()


def test_a_constant_price_does_not_divide_by_zero() -> None:
    bars = constant_price(100)

    result = compute("adx", bars)

    assert result.iloc[-1].tolist() == [0.0, 0.0, 0.0]
