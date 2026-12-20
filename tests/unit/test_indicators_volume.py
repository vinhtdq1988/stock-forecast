"""OBV, MFI, Chaikin A/D so với TA-Lib; VWAP và tỷ lệ khối lượng so với tính tay."""

import numpy as np
import pandas as pd
import pytest
import talib

from tests.helpers.bars import constant_price, rising, sideways, zero_volume
from tests.helpers.indicators import arrays, assert_matches, compute

SERIES = {
    "sideways": lambda: sideways(300),
    "rising": lambda: rising(300),
    "zero_volume": lambda: zero_volume(300, streak=30),
}


@pytest.fixture(params=SERIES)
def bars(request: pytest.FixtureRequest) -> pd.DataFrame:
    return SERIES[request.param]()


def small() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "open": [10.0, 11.0, 12.0],
            "high": [11.0, 12.0, 13.0],
            "low": [9.0, 10.0, 11.0],
            "close": [10.0, 11.0, 12.0],
            "volume": [100, 200, 600],
        }
    )


def test_obv_and_chaikin(bars: pd.DataFrame) -> None:
    high, low, close, volume = arrays(bars)

    assert_matches(compute("obv", bars)["obv"], talib.OBV(close, volume), start=0)
    expected = talib.AD(high, low, close, volume)
    assert_matches(compute("chaikin_ad", bars)["chaikin_ad"], expected, start=0)


def test_mfi() -> None:
    bars = sideways(300)
    high, low, close, volume = arrays(bars)

    assert_matches(compute("mfi", bars)["mfi"], talib.MFI(high, low, close, volume, 14), start=14)


def test_vwap_and_volume_ratio_by_hand() -> None:
    vwap = compute("vwap", small(), n=3)["vwap"]
    ratio = compute("volume_ratio", small(), n=3)["volume_ratio"]

    assert vwap.iloc[-1] == pytest.approx((10 * 100 + 11 * 200 + 12 * 600) / 900)
    assert ratio.iloc[-1] == pytest.approx(600 / 300)


def test_a_window_without_trades_is_not_an_error() -> None:
    bars = zero_volume(100, streak=30)

    assert np.isnan(compute("vwap", bars)["vwap"].iloc[-1])
    assert np.isnan(compute("volume_ratio", bars)["volume_ratio"].iloc[-1])
    assert compute("mfi", bars)["mfi"].iloc[-1] == 50.0


def test_a_constant_price_gives_the_neutral_values() -> None:
    bars = constant_price(60)

    assert compute("mfi", bars)["mfi"].iloc[-1] == 50.0
    assert compute("chaikin_ad", bars)["chaikin_ad"].iloc[-1] == 0.0
