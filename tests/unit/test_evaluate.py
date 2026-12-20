"""Ghép các chỉ số thành khung `metrics.json`."""

import json
from typing import Any

import pandas as pd
import pytest

from stock_analysis.backtest.evaluate import evaluate
from tests.helpers.backtest_frames import BASELINES, BOOTSTRAP, WINDOWS, forecasts


def run(frame: pd.DataFrame) -> dict[str, Any]:
    return evaluate(frame, horizons={"h5": 5}, windows=WINDOWS, bootstrap=BOOTSTRAP, seed=1)["h5"]


@pytest.fixture(scope="module")
def metrics() -> dict[str, Any]:
    return run(forecasts())


def test_the_result_has_every_part_of_the_contract(metrics: dict[str, Any]) -> None:
    assert {
        "n",
        "n_effective",
        "sessions",
        "coverage",
        "balanced_accuracy",
        "accuracy",
        "brier",
        "log_loss",
        "ece",
        "directional",
        "baselines",
        "verdict",
        "per_class",
        "confusion",
        "calibration",
        "by_window",
        "by_year",
        "by_symbol",
        "by_certainty",
        "label_distribution",
    } <= set(metrics)
    assert metrics["n"] == 2 * 74
    assert metrics["sessions"] == 74
    assert set(metrics["directional"]) == {"hit_rate", "base_rate", "diff", "ci"}
    json.dumps(metrics, allow_nan=False)


def test_main_figures_have_intervals_around_them(metrics: dict[str, Any]) -> None:
    for name in ("balanced_accuracy", "accuracy", "brier"):
        value, (low, high) = metrics[name]["value"], metrics[name]["ci"]
        assert low <= value <= high
    assert 0 < metrics["n_effective"] < 10 * metrics["n"]


def test_a_skilful_model_beats_every_baseline(metrics: dict[str, Any]) -> None:
    assert set(metrics["baselines"]) == set(BASELINES)
    for found in metrics["baselines"].values():
        assert found["diff"] == pytest.approx(
            metrics["balanced_accuracy"]["value"] - found["balanced_accuracy"]
        )
        assert found["ci"][0] > 0
        assert found["windows_better"] == 2
        assert found["verdict"] == "better"
    assert metrics["verdict"] == "better"
    assert metrics["baselines"]["climatology"]["brier"] > metrics["brier"]["value"]


def test_an_unskilled_model_is_not_judged_better() -> None:
    found = run(forecasts(hit=0.0))

    assert found["verdict"] != "better"


def test_results_are_split_by_window_year_symbol_and_certainty(metrics: dict[str, Any]) -> None:
    assert list(metrics["by_window"]) == ["2019H2", "2020H1"]
    assert metrics["by_window"]["2019H2"]["actual_sessions"] == 40
    assert list(metrics["by_year"]) == ["2019", "2020"]
    assert list(metrics["by_symbol"]) == ["AAA", "BBB"]
    assert list(metrics["by_certainty"]) == ["certain", "uncertain"]
    assert sum(part["n"] for part in metrics["by_certainty"].values()) == metrics["n"]
    symbol = metrics["by_symbol"]["AAA"]
    assert symbol["n"] == 74
    for name in ("accuracy_ci", "brier_ci"):
        assert symbol[name][0] < symbol[name][1]
    assert symbol["hit_rate"] is not None
    assert symbol["coverage"] is not None
    assert symbol["base_rate"] is not None


def test_a_window_without_up_or_down_forecasts_has_no_hit_rate() -> None:
    frame = forecasts()
    frame.loc[frame["window_id"] == "2019H2", "label"] = "SIDEWAYS"

    found = run(frame)["by_window"]["2019H2"]

    assert (found["coverage"], found["hit_rate"], found["base_rate"]) == (0.0, None, None)


def test_labels_are_counted_by_symbol_and_year_of_scored_forecasts() -> None:
    frame = forecasts(("AAA",))
    frame["actual"] = None
    for position, label in [(0, "UP"), (1, "UP"), (2, "DOWN"), (40, "SIDEWAYS"), (41, "DOWN")]:
        frame.loc[position, "actual"] = label

    found = run(frame)

    assert found["label_distribution"] == {
        "AAA": {
            "2019": {"UP": 2, "SIDEWAYS": 0, "DOWN": 1},
            "2020": {"UP": 0, "SIDEWAYS": 1, "DOWN": 1},
        }
    }
    assert found["n"] == 5


def test_symbols_are_resampled_on_the_same_days() -> None:
    one = run(forecasts(("AAA",)))
    two = run(forecasts(("AAA", "BBB")))

    # Hai mã giống hệt nhau không thêm thông tin: lấy chung khối ngày nên khoảng không hẹp lại.
    assert two["accuracy"]["ci"] == pytest.approx(one["accuracy"]["ci"])


def test_nothing_to_score_is_inconclusive_not_an_error() -> None:
    frame = forecasts()
    frame["actual"] = None

    found = run(frame)

    assert (found["n"], found["verdict"]) == (0, "inconclusive")
    assert found["balanced_accuracy"] == {"value": None, "ci": None}
    assert found["by_symbol"] == {}
