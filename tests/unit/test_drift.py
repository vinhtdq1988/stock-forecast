"""Hàm drift: PSI, đặc trưng, phân phối tín hiệu, ngưỡng và chuỗi phiên vượt (FR-036)."""

import math
from datetime import date, timedelta

import numpy as np
import pandas as pd
import pytest

from stock_analysis.backtest.drift import (
    FORECAST_SHARES,
    MIN_SESSIONS,
    build_reference,
    feature_observations,
    forecast_observations,
    measure,
    psi,
    signal_observations,
    trailing_streak,
    unlocked_spans,
)

START = date(2020, 1, 1)


def day(number: int) -> date:
    return START + timedelta(days=number)


def numbers(values: np.ndarray, first: int = 0) -> pd.DataFrame:
    """Mỗi phiên một giá trị."""
    return pd.DataFrame({"day": [day(first + i) for i in range(len(values))], "value": values})


def signals(directions: list[int], *, silent: bool = False) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "symbol": "AAA",
            "horizon": "h5",
            "as_of_date": [day(i) for i in range(len(directions))],
            "analyzer_id": "trend",
            "direction": directions,
            "strength": 0.0 if silent else 0.5,
            "confidence": 0.5,
        }
    )


# --- PSI ---


def test_psi_matches_the_hand_calculation() -> None:
    # (0,6 − 0,5)·ln(0,6/0,5) + (0,4 − 0,5)·ln(0,4/0,5) = 0,1·0,18232 + 0,1·0,22314
    assert psi([0.6, 0.4], [0.5, 0.5]) == pytest.approx(0.0405465, abs=1e-6)
    assert psi([0.5, 0.5], [0.5, 0.5]) == 0


def test_an_empty_bin_gives_a_finite_number() -> None:
    # Khoảng rỗng được nâng lên 0,0001: (1 − 0,5)·ln 2 + (0,0001 − 0,5)·ln(0,0001/0,5)
    expected = 0.5 * math.log(2) + (0.0001 - 0.5) * math.log(0.0001 / 0.5)

    assert psi([1.0, 0.0], [0.5, 0.5]) == pytest.approx(expected)
    assert math.isfinite(psi([0.0, 1.0], [1.0, 0.0]))


def test_the_same_distribution_scores_low_and_a_shifted_one_high() -> None:
    rng = np.random.default_rng(3)
    reference = build_reference(
        {"feature:ret_1": numbers(rng.normal(size=2000))}, window=200, quantile=0.99
    )["feature:ret_1"]

    same = measure(numbers(rng.normal(size=1000)), reference)
    shifted = measure(numbers(rng.normal(loc=1.0, size=1000)), reference)

    assert same is not None
    assert shifted is not None
    assert same.value is not None
    assert shifted.value is not None
    assert same.value < 0.05
    assert shifted.value > 0.5
    assert (same.exceeded, shifted.exceeded) == (False, True)


# --- Đặc trưng và phân phối ---


def test_features_are_ratios_and_match_the_hand_calculation() -> None:
    closes = [100.0 * 1.01**i for i in range(30)]
    bars = pd.DataFrame(
        {
            "date": pd.to_datetime([day(i) for i in range(30)]),
            "high": [close * 1.02 for close in closes],
            "low": [close * 0.99 for close in closes],
            "close": closes,
            "volume": [1000] * 29 + [2000],
        }
    )

    found = feature_observations([bars])

    last = {name: table["value"].iloc[-1] for name, table in found.items()}
    assert last["feature:ret_1"] == pytest.approx(0.01)
    assert last["feature:range_pct"] == pytest.approx(0.03)
    assert last["feature:volume_ratio"] == pytest.approx(2000 / 1050)
    assert last["feature:vol_20"] == pytest.approx(0.0, abs=1e-12)
    # Giá gấp mười lần không đổi số đo nào.
    scaled = bars.assign(**{name: bars[name] * 10 for name in ("high", "low", "close")})
    for name, table in feature_observations([scaled]).items():
        assert table["value"].to_numpy() == pytest.approx(found[name]["value"].to_numpy())


def test_signal_and_forecast_shares_match_the_hand_calculation() -> None:
    rows = pd.concat([signals([1, 1, -1, 0]), signals([0], silent=True).assign(symbol="BBB")])

    found = signal_observations(rows, analyzers=["trend", "momentum"])

    # Thứ tự lớp: tăng, đi ngang, giảm, im lặng.
    assert found["signal:trend:h5"]["value"].tolist() == [0, 0, 2, 1, 3]
    # Phương pháp không cho dòng nào thì tính là im lặng.
    assert found["signal:momentum:h5"]["value"].tolist() == [3] * 5

    labels = pd.DataFrame(
        {"horizon": "h5", "as_of_date": [day(0), day(1)], "label": ["UP", "DOWN"]}
    )
    assert forecast_observations(labels)["forecast:h5"]["value"].tolist() == [0, 2]
    assert FORECAST_SHARES == 3


def test_a_method_that_went_silent_is_detected() -> None:
    rng = np.random.default_rng(5)
    usual = signal_observations(
        signals([int(v) for v in rng.integers(-1, 2, 400)]), analyzers=["trend"]
    )
    reference = build_reference(usual, window=60, quantile=0.99)["signal:trend:h5"]

    found = measure(
        signal_observations(signals([0] * 60, silent=True), analyzers=["trend"])["signal:trend:h5"],
        reference,
    )

    assert found is not None
    assert found.exceeded


def test_too_few_sessions_give_no_measure() -> None:
    reference = build_reference(
        {"feature:ret_1": numbers(np.arange(100.0))}, window=30, quantile=0.99
    )["feature:ret_1"]

    assert measure(numbers(np.arange(MIN_SESSIONS - 1.0)), reference) is None
    # Dữ liệu phát triển ngắn hơn một cửa sổ thì không đặt được ngưỡng.
    assert build_reference({"x": numbers(np.arange(29.0))}, window=30, quantile=0.99) == {}


# --- Ngưỡng ---


def test_the_limit_is_the_quantile_of_the_sliding_windows() -> None:
    values = np.array([0.0, 0.0, 1.0, 1.0])
    table = {"forecast:h5": numbers(values)}

    reference = build_reference(table, window=2, quantile=0.5)["forecast:h5"]

    # Ba cửa sổ: (0, 0), (0, 1), (1, 1); tham chiếu là nửa 0, nửa 1.
    pure = psi([1.0, 0.0, 0.0], [0.5, 0.5, 0.0])
    assert reference.windows == 3
    assert reference.shares == (0.5, 0.5, 0.0)
    assert reference.limit == pytest.approx(np.quantile([pure, 0.0, pure], 0.5))


def test_without_a_reference_only_the_observation_is_recorded() -> None:
    found = measure(numbers(np.arange(30.0)), None)

    assert found is not None
    assert (found.value, found.limit, found.exceeded) == (None, None, False)
    assert found.sessions == 30


def test_the_streak_restarts_after_a_quiet_session() -> None:
    assert trailing_streak([True, True, True]) == 3
    assert trailing_streak([True, True, False, True]) == 1
    assert trailing_streak([True, False]) == 0
    assert trailing_streak([]) == 0


def test_locked_windows_are_outside_the_development_spans() -> None:
    locked = [(day(10), day(19)), (day(30), day(39))]

    assert unlocked_spans(day(0), day(50), locked) == [
        (day(0), day(9)),
        (day(20), day(29)),
        (day(40), day(50)),
    ]
    assert unlocked_spans(day(12), day(18), locked) == []
