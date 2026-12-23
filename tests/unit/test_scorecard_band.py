"""Dải kỳ vọng của scorecard (F11.01): vị trí so với dải, cực tính, predictor ổn định."""

from typing import Any

import pytest

from stock_analysis.backtest.scorecard import (
    POLARITY,
    ScorecardSettings,
    build_scorecard,
    position_of,
    quality_of,
)
from tests.helpers.backtest_frames import BOOTSTRAP
from tests.helpers.scorecard_rows import scored_rows, stable_forecasts

METRICS = ("balanced_accuracy", "brier", "directional_diff")


def settings(**changes: Any) -> ScorecardSettings:
    values: dict[str, Any] = {
        "horizons": {"h5": 5},
        "windows": (60,),
        "band": (0.05, 0.95),
        "min_effective_samples": 1,
        "bootstrap": BOOTSTRAP,
        "seed": 11,
    }
    return ScorecardSettings(**{**values, **changes})


def cell(payload: dict[str, Any], window: str = "60") -> dict[str, Any]:
    (found,) = [
        item for item in payload["cells"] if (item["kind"], item["window"]) == ("all", window)
    ]
    return found


@pytest.mark.parametrize(
    ("value", "expected"),
    [(0.1, "below"), (0.2, "within"), (0.5, "within"), (0.8, "within"), (0.9, "above")],
)
def test_position_against_the_band(value: float, expected: str) -> None:
    assert position_of(value, [0.2, 0.8]) == expected


def test_no_band_or_no_value_has_no_position() -> None:
    assert position_of(0.5, None) == "none"
    assert position_of(None, [0.2, 0.8]) == "none"


def test_polarity_depends_on_the_metric() -> None:
    assert POLARITY["brier"] == -1
    assert POLARITY["balanced_accuracy"] == POLARITY["directional_diff"] == 1
    # Brier càng thấp càng tốt; hai chỉ số còn lại càng cao càng tốt.
    assert quality_of("brier", "below") == "good"
    assert quality_of("brier", "above") == "bad"
    for name in ("balanced_accuracy", "directional_diff"):
        assert quality_of(name, "above") == "good"
        assert quality_of(name, "below") == "bad"
    for name in METRICS:
        assert quality_of(name, "within") == "neutral"
        assert quality_of(name, "none") == "none"


def test_without_a_backtest_the_band_is_empty_with_a_reason() -> None:
    live = scored_rows(stable_forecasts(70, seed=1))

    found = cell(build_scorecard(live, backtest=None, settings=settings()))

    assert found["band_reason"] == "no_backtest"
    for name in METRICS:
        metric = found["metrics"][name]
        assert (metric["band"], metric["position"], metric["quality"]) == (None, "none", "none")


def test_a_backtest_shorter_than_the_window_gives_no_band() -> None:
    live = scored_rows(stable_forecasts(70, seed=1))

    found = cell(build_scorecard(live, backtest=stable_forecasts(30, seed=2), settings=settings()))

    assert found["band_reason"] == "backtest_too_short"
    assert found["metrics"]["brier"]["band"] is None


def test_a_better_live_model_is_above_the_band_and_marked_good() -> None:
    backtest = stable_forecasts(400, seed=2, hit=0.0)
    live = scored_rows(stable_forecasts(70, seed=3, hit=0.9))

    found = cell(build_scorecard(live, backtest=backtest, settings=settings()))

    assert found["band_reason"] is None
    metrics = found["metrics"]
    assert metrics["balanced_accuracy"]["position"] == "above"
    assert metrics["balanced_accuracy"]["quality"] == "good"
    assert metrics["brier"]["position"] == "below"
    assert metrics["brier"]["quality"] == "good"
    low, high = metrics["balanced_accuracy"]["band"]
    assert low < high < metrics["balanced_accuracy"]["value"]


def test_a_worse_live_model_is_below_the_band_and_marked_bad() -> None:
    backtest = stable_forecasts(400, seed=2, hit=0.9)
    live = scored_rows(stable_forecasts(70, seed=3, hit=0.0))

    found = cell(build_scorecard(live, backtest=backtest, settings=settings()))

    metrics = found["metrics"]
    assert metrics["balanced_accuracy"]["position"] == "below"
    assert metrics["balanced_accuracy"]["quality"] == "bad"
    assert metrics["brier"]["position"] == "above"
    assert metrics["brier"]["quality"] == "bad"


def test_a_cell_that_is_insufficient_is_never_marked_good_or_bad() -> None:
    backtest = stable_forecasts(400, seed=2, hit=0.0)
    live = scored_rows(stable_forecasts(70, seed=3, hit=0.9))

    found = cell(
        build_scorecard(live, backtest=backtest, settings=settings(min_effective_samples=10**6))
    )

    assert found["status"] == "insufficient"
    for name in METRICS:
        assert found["metrics"][name]["position"] in {"above", "below", "within"}
        assert found["metrics"][name]["quality"] == "none"


def test_the_band_is_wider_when_it_covers_more_of_the_distribution() -> None:
    backtest = stable_forecasts(400, seed=2)
    live = scored_rows(stable_forecasts(70, seed=3))

    narrow = cell(build_scorecard(live, backtest=backtest, settings=settings(band=(0.25, 0.75))))
    wide = cell(build_scorecard(live, backtest=backtest, settings=settings(band=(0.05, 0.95))))

    for name in METRICS:
        narrow_low, narrow_high = narrow["metrics"][name]["band"]
        wide_low, wide_high = wide["metrics"][name]["band"]
        assert wide_low <= narrow_low <= narrow_high <= wide_high


def test_the_cumulative_window_uses_all_live_sessions_for_its_band() -> None:
    backtest = stable_forecasts(400, seed=2)
    live = scored_rows(stable_forecasts(70, seed=3))

    found = cell(build_scorecard(live, backtest=backtest, settings=settings()), window="all")

    assert found["metrics"]["brier"]["band"] is not None


def test_a_stable_predictor_stays_inside_its_own_band_about_nine_times_in_ten() -> None:
    # F11.01: dải 5%–95% của chính nó thì khoảng 90% số cửa sổ nằm trong dải.
    backtest = stable_forecasts(600, seed=100)
    trials, inside = 80, 0
    for trial in range(trials):
        live = scored_rows(stable_forecasts(60, seed=1000 + trial))
        found = cell(build_scorecard(live, backtest=backtest, settings=settings()))
        inside += found["metrics"]["balanced_accuracy"]["position"] == "within"

    assert 0.80 <= inside / trials <= 0.98
