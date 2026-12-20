"""Phương pháp biến động và phá vỡ (F5.04)."""

from typing import Any

import numpy as np
import pytest

from stock_analysis.analyzers.levels import key_levels
from stock_analysis.analyzers.volatility_breakout import (
    VolatilityBreakoutAnalyzer,
    judge_breakout,
    squeeze_flags,
)
from stock_analysis.config.schema import VolatilityBreakoutParams
from tests.helpers.analysis import context_at
from tests.helpers.bars import constant_price, squeeze_breakout
from tests.helpers.indicators import load_builtin_plugins

load_builtin_plugins()

PARAMS = VolatilityBreakoutParams()
AFTER = 5
BARS = squeeze_breakout(300, squeeze=40, after=AFTER)


def signal_at(position: int, bars: Any = BARS) -> Any:
    signals = VolatilityBreakoutAnalyzer(PARAMS).analyze(context_at(bars, position))
    assert [s.horizon for s in signals] == ["h5", "h20"]
    return signals[0]


def test_a_squeeze_followed_by_a_breakout_goes_up() -> None:
    signal = signal_at(len(BARS) - AFTER)

    assert signal.direction == 1
    assert signal.strength == 1.0
    assert signal.confidence == PARAMS.squeeze_confidence
    assert signal.metadata["breakout"] == 1


def test_a_downward_breakout_goes_down() -> None:
    bars = squeeze_breakout(300, squeeze=40, after=AFTER, direction=-1)

    assert signal_at(len(bars) - AFTER, bars).direction == -1


def test_during_the_squeeze_there_is_no_direction_yet() -> None:
    quiet = [signal_at(position) for position in range(len(BARS) - AFTER - 10, len(BARS) - AFTER)]

    squeezed = [s for s in quiet if s.direction == 0 and s.metadata["squeeze"]]
    assert squeezed
    assert all((s.strength, s.confidence) == (0.0, 0.0) for s in squeezed)


def test_support_is_below_and_resistance_is_above_the_price() -> None:
    for position in (200, len(BARS) - AFTER, len(BARS) - 1):
        signal = signal_at(position)
        close = BARS["close"].iloc[position]
        levels = signal.metadata["key_levels"]

        assert levels["supports"]
        assert all(level < close for level in levels["supports"])
        assert all(level > close for level in levels["resistances"])


@pytest.mark.parametrize(("squeezed", "confidence"), [(False, 0.5), (True, 0.75)])
def test_strength_and_confidence_by_hand(squeezed: bool, confidence: float) -> None:
    # Vượt đỉnh Donchian 0,1 × ATR: 0,5 + 0,5 × (0,1 / 0,25) = 0,7.
    result = judge_breakout(
        close=101.0, upper=100.0, lower=90.0, atr=10.0, squeezed=squeezed, params=PARAMS
    )

    assert result[0] == 1
    assert result[1] == pytest.approx(0.7)
    assert result[2] == confidence


@pytest.mark.parametrize(
    ("close", "atr", "expected"),
    [(80.0, 4.0, -1), (95.0, 4.0, 0), (101.0, 0.0, 0), (101.0, float("nan"), 0)],
)
def test_direction_needs_a_break_and_a_range(close: float, atr: float, expected: int) -> None:
    result = judge_breakout(
        close=close, upper=100.0, lower=90.0, atr=atr, squeezed=True, params=PARAMS
    )

    assert result[0] == expected


def test_a_constant_price_gives_no_opinion() -> None:
    signal = signal_at(-1, constant_price(200))

    assert (signal.direction, signal.strength, signal.confidence) == (0, 0.0, 0.0)


def test_squeeze_is_the_lowest_share_of_the_window() -> None:
    bandwidth = np.array([5.0, 4.0, 3.0, 2.0, 1.0, 6.0, np.nan])

    flags = squeeze_flags(bandwidth, window=5, percentile=0.2)

    assert flags.tolist() == [False, False, False, False, True, False, False]


def test_levels_by_hand() -> None:
    high = np.array([12.0, 13.0, 15.0, 13.0, 12.0, 12.0, 11.0])
    low = high - 2
    close = high - 1

    levels = key_levels(high, low, close, upper=16.0, lower=8.0, swing_window=2)

    # Pivot phiên trước (12, 10, 11): P = 11, R1 = 12, S1 = 10, R2 = 13, S2 = 9. S1 trùng giá
    # đóng cửa nên không thuộc phía nào; 15 là đỉnh đã xác nhận. Mức gần giá nhất đứng trước.
    assert levels == {"supports": [9.0, 8.0], "resistances": [11.0, 12.0, 13.0, 15.0, 16.0]}
