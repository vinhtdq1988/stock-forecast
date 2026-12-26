"""Nhận diện chế độ thị trường (spec 003, US3)."""

import inspect
from datetime import date

import numpy as np
import pandas as pd
import pytest

from stock_analysis.core import regime
from stock_analysis.core.regime import RegimeHistory, RegimeParams, detect_regime, regime_history

DAYS = pd.bdate_range("2020-01-01", periods=400)
LAST = DAYS[-1].date()
PARAMS = RegimeParams()


def index(drift: float = 0.0, *, wild: int = 0) -> pd.DataFrame:
    """Lợi suất đổi dấu mỗi phiên quanh `drift`; `wild` phiên cuối dao động mạnh gấp mười."""
    size = np.linspace(0.0052, 0.0048, len(DAYS))  # lặng dần, nên phiên cuối không phải đỉnh
    if wild:
        size[-wild:] = 0.05
    signs = np.where(np.arange(len(DAYS)) % 2, 1.0, -1.0)
    return pd.DataFrame({"date": DAYS, "close": 1000 * np.exp(np.cumsum(drift + signs * size))})


@pytest.mark.parametrize(
    ("bars", "expected"),
    [
        (index(0.003), "trending_up"),
        (index(-0.003), "trending_down"),
        (index(), "ranging"),
        (index(wild=20), "high_vol"),
        # Vừa tăng vừa biến động mạnh: biến động được xét trước.
        (index(0.003, wild=20), "high_vol"),
    ],
)
def test_each_regime_is_recognised(bars: pd.DataFrame, expected: str) -> None:
    assert detect_regime(bars, LAST, PARAMS) == expected


def test_too_little_history_gives_no_regime() -> None:
    bars = index(0.003)
    first = PARAMS.lookback

    assert detect_regime(bars.iloc[:first], LAST, PARAMS) is None
    assert detect_regime(bars.iloc[: first + 1], LAST, PARAMS) == "trending_up"
    assert detect_regime(bars, date(2019, 1, 1), PARAMS) is None


def test_the_history_and_a_single_day_agree() -> None:
    bars = index(0.003, wild=60)
    history = regime_history(bars, PARAMS)

    for day in DAYS[250::7]:
        assert history.at(day.date()) == detect_regime(bars, day.date(), PARAMS)


def test_a_day_without_a_session_uses_the_session_before_it() -> None:
    history = RegimeHistory([date(2024, 1, 5)], ["ranging"])

    assert history.at(date(2024, 1, 7)) == "ranging"
    assert history.at(date(2024, 1, 4)) is None


def test_market_breadth_is_used_only_when_a_source_gives_it() -> None:
    bars = index(0.003)

    assert detect_regime(bars, LAST, PARAMS) == "trending_up"
    assert detect_regime(bars, LAST, PARAMS, breadth={LAST: 0.3}) == "ranging"
    assert detect_regime(bars, LAST, PARAMS, breadth={LAST: 0.7}) == "trending_up"
    # Không có tham số nào nhận giá từng mã, nên không thể tính độ rộng từ các mã pilot.
    for function in (regime.detect_regime, regime.regime_history):
        assert not {"bars", "symbols", "prices"} & set(inspect.signature(function).parameters)
