"""Phương pháp động lượng (F5.03)."""

import numpy as np
import pytest

from stock_analysis.analyzers.divergence import find_divergence
from stock_analysis.analyzers.momentum import (
    Judgement,
    MomentumAnalyzer,
    add_divergence,
    build_reasons,
    judge_state,
)
from stock_analysis.config.schema import MomentumParams
from stock_analysis.core.models import Reason
from tests.helpers.analysis import context_at
from tests.helpers.bars import rising
from tests.helpers.indicators import load_builtin_plugins

load_builtin_plugins()

PARAMS = MomentumParams()
NONE: Judgement = (0, 0.0, 0.0)


def state(
    rsi: float, k: float, cci: float, *, adx: float = 15, plus: float = 20, minus: float = 20
) -> tuple[int, float, float]:
    return judge_state(rsi=rsi, k=k, cci=cci, adx=adx, plus_di=plus, minus_di=minus, params=PARAMS)


def test_an_oversold_range_expects_a_rebound_by_hand() -> None:
    direction, strength, confidence = state(24, 10, -150)

    # e = (0,2 + 0,5 + 0,5) / 3 = 0,4.
    assert direction == 1
    assert strength == pytest.approx(0.7)
    assert confidence == pytest.approx(1.0)


def test_an_overbought_range_expects_a_fall() -> None:
    direction, strength, confidence = state(85, 90, 50)

    # RSI: (85 − 70) / 30 = 0,5; %K: (90 − 80) / 20 = 0,5; CCI không bỏ phiếu.
    assert (direction, strength) == (-1, pytest.approx(0.75))
    assert confidence == pytest.approx(2 / 3)


def test_opposing_votes_cancel() -> None:
    assert state(25, 90, 0) == NONE


def test_a_trend_continuation_by_hand() -> None:
    direction, strength, confidence = state(65, 85, 90, adx=30, plus=30, minus=10)

    assert direction == 1
    assert strength == pytest.approx(0.75)
    assert confidence == pytest.approx(1 - 0.5 / 3)


def test_a_downtrend_continuation() -> None:
    direction, strength, confidence = state(40, 15, -150, adx=30, plus=10, minus=30)

    assert (direction, strength) == (-1, pytest.approx(0.5))
    assert confidence == pytest.approx(1 - 0.5 * 2 / 3)


def test_an_overbought_strong_uptrend_never_says_down() -> None:
    direction, strength, confidence = state(90, 95, 250, adx=40, plus=40, minus=5)

    assert (direction, strength, confidence) == (1, 1.0, 0.5)


@pytest.mark.parametrize(
    ("rsi", "plus", "minus"),
    [(45, 30, 10), (55, 10, 30), (50, 30, 10), (60, 20, 20)],
)
def test_rsi_against_the_trend_is_no_opinion(rsi: float, plus: float, minus: float) -> None:
    assert state(rsi, 50, 0, adx=30, plus=plus, minus=minus) == NONE


def test_the_three_ways_to_add_a_divergence() -> None:
    bullish: Judgement = (1, 0.6, 0.5)

    assert add_divergence(NONE, 1, PARAMS) == (1, 0.5, 0.5)
    assert add_divergence(bullish, 1, PARAMS) == (1, 0.6, 0.75)
    assert add_divergence(bullish, -1, PARAMS) == NONE
    assert add_divergence(bullish, 0, PARAMS) == bullish
    assert add_divergence(NONE, -1, PARAMS) == (-1, 0.5, 0.5)


def reasons_for(rsi: float, k: float, cci: float, *, adx: float = 15) -> list[Reason]:
    """Lý do của tín hiệu trong thị trường đi ngang với các giá trị chỉ báo cho trước."""
    values = {"rsi": rsi, "k": k, "cci": cci, "adx": adx, "plus_di": 20.0, "minus_di": 20.0}
    judged = judge_state(**values, params=PARAMS)
    return build_reasons(values, judged, 0, PARAMS)


@pytest.mark.parametrize(
    ("rsi", "k", "cci", "named", "not_named"),
    [
        # Chỉ Stochastic dưới 20: RSI = 40 chưa quá bán nên không được nêu.
        (40, 10, 0, ["Stochastic %K=10"], ["RSI", "CCI"]),
        # Chỉ CCI dưới −100.
        (40, 50, -150, ["CCI=-150"], ["RSI", "Stochastic"]),
        # Chỉ RSI dưới 30.
        (24, 50, 0, ["RSI=24"], ["Stochastic", "CCI"]),
        # Cả ba cùng quá bán.
        (24, 10, -150, ["RSI=24", "Stochastic %K=10", "CCI=-150"], []),
        # Quá mua do Stochastic và CCI, RSI chưa vượt 70.
        (60, 90, 150, ["Stochastic %K=90", "CCI=150"], ["RSI"]),
    ],
)
def test_the_reason_names_only_the_indicators_that_crossed_a_threshold(
    rsi: float, k: float, cci: float, named: list[str], not_named: list[str]
) -> None:
    [reason] = reasons_for(rsi, k, cci)

    for text in named:
        assert text in reason.text
    for text in not_named:
        assert text not in reason.text
    assert set(reason.values) - {"adx"} == {
        {"RSI": "rsi", "Stochastic": "k", "CCI": "cci"}[text.split("=")[0].split(" ")[0]]
        for text in named
    }


def test_the_reason_keeps_its_code_and_the_market_state() -> None:
    [oversold] = reasons_for(40, 10, 0)
    [overbought] = reasons_for(60, 90, 150)

    assert oversold.code == "MOMENTUM_OVERSOLD"
    assert overbought.code == "MOMENTUM_OVERBOUGHT"
    assert "quá bán" in oversold.text
    assert "quá mua" in overbought.text
    assert "đi ngang (ADX=15)" in oversold.text


def test_a_trend_continuation_reason_still_names_the_rsi() -> None:
    values = {"rsi": 65.0, "k": 85.0, "cci": 90.0, "adx": 30.0, "plus_di": 30.0, "minus_di": 10.0}
    judged = judge_state(**values, params=PARAMS)

    [reason] = build_reasons(values, judged, 0, PARAMS)

    assert reason.code == "MOMENTUM_CONTINUE_UP"
    assert "RSI=65" in reason.text


def dips(*points: tuple[int, float], size: int = 80, base: float = 100.0) -> np.ndarray:
    """Chuỗi quanh `base`, có đáy hoặc đỉnh nhọn tại các vị trí cho trước."""
    values = np.full(size, base)
    for position, value in points:
        values[position - 3 : position + 4] = base + (value - base) * np.array(
            [0.25, 0.5, 0.75, 1.0, 0.75, 0.5, 0.25]
        )
    return values


def divergence(high: np.ndarray, low: np.ndarray, rsi: np.ndarray, window: int = 60) -> int:
    return find_divergence(high, low, rsi, swing_window=5, window=window)


FLAT = np.full(80, 100.0)


def test_a_lower_low_with_a_higher_rsi_is_bullish() -> None:
    low = dips((40, 90), (65, 85))
    rsi = dips((40, 25), (65, 35), base=50)

    assert divergence(FLAT, low, rsi) == 1


def test_a_higher_high_with_a_lower_rsi_is_bearish() -> None:
    high = dips((40, 110), (65, 115))
    rsi = dips((40, 75), (65, 65), base=50)

    assert divergence(high, FLAT, rsi) == -1


def test_both_swings_must_be_inside_the_window() -> None:
    low = dips((10, 90), (65, 85))
    rsi = dips((10, 25), (65, 35), base=50)

    assert divergence(FLAT, low, rsi, window=60) == 0
    assert divergence(FLAT, low, rsi, window=70) == 1


def test_an_unconfirmed_swing_is_not_used() -> None:
    low = dips((40, 90), (65, 85))
    rsi = dips((40, 25), (65, 35), base=50)

    assert divergence(FLAT[:69], low[:69], rsi[:69]) == 0


def test_the_newer_of_two_divergences_wins_and_a_tie_is_none() -> None:
    low = dips((20, 90), (40, 85))
    high = dips((45, 110), (65, 115))
    rsi = np.full(80, 50.0)
    rsi[[20, 40, 45, 65]] = [25, 35, 75, 65]

    assert divergence(high, low, rsi) == -1

    # Hai đỉnh và hai đáy có swing mới nhất cùng ở phiên 40.
    low = dips((22, 90), (40, 85))
    high = dips((30, 110), (40, 115))
    rsi = np.full(80, 50.0)
    rsi[[22, 30, 40]] = [20, 60, 30]

    assert divergence(FLAT, low, rsi) == 1
    assert divergence(high, FLAT, rsi) == -1
    assert divergence(high, low, rsi) == 0


def test_the_analyzer_gives_the_same_signal_to_both_horizons() -> None:
    signals = MomentumAnalyzer(PARAMS).analyze(context_at(rising(300)))

    assert [s.horizon for s in signals] == ["h5", "h20"]
    first, second = (s.model_dump(exclude={"horizon"}) for s in signals)
    assert first == second
    # Tăng liên tục: xu hướng mạnh và RSI trên 70, nên không đánh ngược.
    assert signals[0].direction == 1
