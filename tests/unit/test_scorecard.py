"""Scorecard của dự báo thật (FR-019): một ví dụ tính tay, khớp `evaluate()`, cửa sổ, baseline."""

import json
from datetime import date
from typing import Any

import pandas as pd
import pytest

from stock_analysis.backtest.baselines import BASELINES
from stock_analysis.backtest.engine import COLUMNS
from stock_analysis.backtest.evaluate import evaluate
from stock_analysis.backtest.scorecard import ScorecardSettings, build_scorecard, live_frame
from stock_analysis.config.schema import BootstrapConfig
from tests.helpers.backtest_frames import BOOTSTRAP, WINDOWS, forecasts
from tests.helpers.scorecard_rows import scored_rows

SEED = 7


def settings(**changes: Any) -> ScorecardSettings:
    values: dict[str, Any] = {
        "horizons": {"h5": 5},
        "windows": (60, 120, 250),
        "band": (0.05, 0.95),
        "min_effective_samples": 1,
        "bootstrap": BOOTSTRAP,
        "seed": SEED,
    }
    return ScorecardSettings(**{**values, **changes})


def cell(
    payload: dict[str, Any],
    *,
    window: str = "all",
    kind: str = "all",
    scope: str = "all",
    horizon: str = "h5",
) -> dict[str, Any]:
    found = [
        item
        for item in payload["cells"]
        if (item["kind"], item["scope"], item["horizon"], item["window"])
        == (kind, scope, horizon, window)
    ]
    assert len(found) == 1, (kind, scope, horizon, window)
    return found[0]


def small_frame() -> pd.DataFrame:
    """Sáu ngày, một mã. Tính tay: xem `test_a_hand_calculated_example`."""
    days = [d.date() for d in pd.bdate_range("2024-06-03", periods=6)]
    actual = ["UP", "UP", "SIDEWAYS", "SIDEWAYS", "DOWN", "DOWN"]
    label = ["UP", "SIDEWAYS", "SIDEWAYS", "UP", "DOWN", "DOWN"]
    persistence = ["UP", "UP", "UP", "SIDEWAYS", "SIDEWAYS", "DOWN"]
    points = {"UP": (0.6, 0.2, 0.2), "SIDEWAYS": (0.2, 0.6, 0.2), "DOWN": (0.2, 0.2, 0.6)}
    third = 1 / 3
    rows = []
    for number, day in enumerate(days):
        up, side, down = points[label[number]]
        rows.append(
            {
                "symbol": "AAA",
                "horizon": "h5",
                "as_of_date": day,
                "window_id": "live",
                "p_up": up,
                "p_side": side,
                "p_down": down,
                "label": label[number],
                "uncertain": False,
                "confidence": 0.6,
                "agreement": 1.0,
                "ref_close": 1.0,
                "thr": 0.02,
                "actual": actual[number],
                "majority": "SIDEWAYS",
                "buy_hold": "UP",
                "persistence": persistence[number],
                "climatology": "SIDEWAYS",
                "climatology_up": third,
                "climatology_side": third,
                "climatology_down": third,
                "random_up": third,
                "random_side": third,
                "random_down": third,
            }
        )
    return pd.DataFrame(rows, columns=list(COLUMNS))


def test_a_hand_calculated_example() -> None:
    # Tính tay (độc lập với mã):
    #   nhãn thực UP, UP, SIDE, SIDE, DOWN, DOWN; dự báo UP, SIDE, SIDE, UP, DOWN, DOWN.
    #   Recall: UP 1/2, SIDE 1/2, DOWN 2/2 -> cân bằng = (0.5 + 0.5 + 1) / 3 = 2/3.
    #   Brier từng dòng: 0.24, 1.04, 0.24, 1.04, 0.24, 0.24 -> trung bình 3.04 / 6.
    #   Đúng hướng: dự báo UP hai lần (1 trúng), DOWN hai lần (2 trúng) -> 3/4; tỷ lệ nền
    #   (2 * 2 + 2 * 2) / (6 * 4) = 1/3 -> chênh 0.75 - 1/3 = 5/12.
    #   Baseline cân bằng: majority, buy_hold, climatology, random đều 1/3; persistence 2/3.
    #   Brier của majority (luôn SIDE): 2, 2, 0, 0, 2, 2 -> 8 / 6.
    payload = build_scorecard(
        scored_rows(small_frame()), backtest=None, settings=settings(windows=(3, 10))
    )
    metrics = cell(payload)["metrics"]

    balanced = metrics["balanced_accuracy"]
    assert balanced["value"] == pytest.approx(2 / 3)
    assert balanced["baseline_diff"]["majority"]["diff"] == pytest.approx(1 / 3)
    assert balanced["baseline_diff"]["buy_hold"]["diff"] == pytest.approx(1 / 3)
    assert balanced["baseline_diff"]["climatology"]["diff"] == pytest.approx(1 / 3)
    assert balanced["baseline_diff"]["random"]["diff"] == pytest.approx(1 / 3)
    assert balanced["baseline_diff"]["persistence"]["diff"] == pytest.approx(0.0)
    brier = metrics["brier"]
    assert brier["value"] == pytest.approx(3.04 / 6)
    assert brier["baseline_diff"]["majority"]["diff"] == pytest.approx(3.04 / 6 - 8 / 6)
    assert metrics["directional_diff"]["value"] == pytest.approx(0.75 - 1 / 3)
    found = cell(payload)
    assert (found["n"], found["sessions"]) == (6, 6)


def test_the_result_can_be_written_as_json() -> None:
    payload = build_scorecard(
        scored_rows(small_frame()), backtest=None, settings=settings(windows=(3, 10))
    )

    json.dumps(payload, allow_nan=False)


def test_a_window_takes_the_latest_sessions_with_outcomes() -> None:
    payload = build_scorecard(
        scored_rows(small_frame()), backtest=None, settings=settings(windows=(3, 10))
    )

    last_three = cell(payload, window="3")
    assert (last_three["n"], last_three["sessions"]) == (3, 3)
    # Ba ngày cuối: dự báo UP/DOWN/DOWN, nhãn thực SIDE/DOWN/DOWN -> recall SIDE 0, DOWN 1.
    assert last_three["metrics"]["balanced_accuracy"]["value"] == pytest.approx(0.5)


def test_scorecard_agrees_with_evaluate_on_the_same_forecasts() -> None:
    frame = forecasts()
    rows = scored_rows(frame)
    expected = evaluate(
        live_frame(rows),
        horizons={"h5": 5},
        windows=WINDOWS,
        bootstrap=BOOTSTRAP,
        seed=SEED,
    )["h5"]

    found = cell(build_scorecard(rows, backtest=None, settings=settings()))

    assert found["n"] == expected["n"] == 148
    assert found["sessions"] == expected["sessions"]
    assert found["n_effective"] == expected["n_effective"]
    metrics = found["metrics"]
    assert metrics["balanced_accuracy"]["value"] == pytest.approx(
        expected["balanced_accuracy"]["value"]
    )
    assert metrics["balanced_accuracy"]["ci"] == pytest.approx(expected["balanced_accuracy"]["ci"])
    assert metrics["brier"]["value"] == pytest.approx(expected["brier"]["value"])
    assert metrics["brier"]["ci"] == pytest.approx(expected["brier"]["ci"])
    assert metrics["directional_diff"]["value"] == pytest.approx(expected["directional"]["diff"])
    assert metrics["directional_diff"]["ci"] == pytest.approx(expected["directional"]["ci"])
    for name in BASELINES:
        assert metrics["balanced_accuracy"]["baseline_diff"][name]["diff"] == pytest.approx(
            expected["baselines"][name]["diff"]
        )
        assert metrics["balanced_accuracy"]["baseline_diff"][name]["ci"] == pytest.approx(
            expected["baselines"][name]["ci"]
        )


def test_live_frame_matches_the_backtest_columns_and_skips_incomplete_rows() -> None:
    rows = scored_rows(forecasts())

    frame = live_frame(rows)

    assert list(frame.columns[: len(COLUMNS)]) == list(COLUMNS)
    assert len(frame) == len(rows)
    assert not frame["actual"].isna().any()
    without_random = [
        row.model_copy(
            update={"baselines": tuple(b for b in row.baselines if b.baseline != "random")}
        )
        for row in rows
    ]
    assert live_frame(without_random).empty


def test_a_window_longer_than_the_history_is_not_full() -> None:
    payload = build_scorecard(scored_rows(forecasts()), backtest=None, settings=settings())

    assert cell(payload, window="60")["status"] == "ok"
    for window in ("120", "250"):
        found = cell(payload, window=window)
        assert (found["status"], found["reason"]) == ("insufficient", "window_not_full")
        assert found["metrics"] is None
    assert cell(payload, window="all")["status"] == "ok"
    assert cell(payload, window="all")["reason"] is None


def test_the_cumulative_window_is_always_computed() -> None:
    payload = build_scorecard(
        scored_rows(small_frame()), backtest=None, settings=settings(windows=(250,))
    )

    assert cell(payload, window="250")["status"] == "insufficient"
    assert cell(payload, window="all")["metrics"] is not None


def test_too_few_effective_samples_keep_the_numbers_but_are_insufficient() -> None:
    payload = build_scorecard(
        scored_rows(forecasts()),
        backtest=None,
        settings=settings(min_effective_samples=10**6),
    )

    found = cell(payload, window="60")
    assert (found["status"], found["reason"]) == ("insufficient", "low_effective_samples")
    assert found["n_effective"] is not None
    for name in ("balanced_accuracy", "brier", "directional_diff"):
        assert found["metrics"][name]["value"] is not None
        assert found["metrics"][name]["ci"] is not None
        assert found["metrics"][name]["quality"] == "none"


def test_enough_effective_samples_are_ok() -> None:
    payload = build_scorecard(scored_rows(forecasts()), backtest=None, settings=settings())

    found = cell(payload)
    assert found["status"] == "ok"
    assert found["n_effective"] >= 1


def test_no_outcomes_give_an_empty_insufficient_cell_for_every_window() -> None:
    payload = build_scorecard([], backtest=None, settings=settings())

    assert len(payload["cells"]) == 4
    for item in payload["cells"]:
        assert item["n"] == 0
        assert item["status"] == "insufficient"
        assert item["metrics"] is None
    assert cell(payload, window="all")["reason"] == "low_effective_samples"


def test_every_live_baseline_has_a_difference_with_an_interval() -> None:
    payload = build_scorecard(scored_rows(forecasts()), backtest=None, settings=settings())

    for name in ("balanced_accuracy", "brier", "directional_diff"):
        differences = cell(payload)["metrics"][name]["baseline_diff"]
        assert set(differences) == set(BASELINES)
        for baseline, found in differences.items():
            # Baseline luôn đoán SIDEWAYS không có dự báo tăng hay giảm: “không tính được” (trống).
            if name == "directional_diff" and baseline in {"majority", "climatology"}:
                assert (found["diff"], found["ci"]) == (None, None)
                continue
            assert found["diff"] is not None
            assert found["ci"][0] <= found["ci"][1]


def test_rows_by_symbol_and_by_method_only_have_value_interval_and_n() -> None:
    frame = forecasts()
    payload = build_scorecard(
        scored_rows(frame, analyzers=("trend", "momentum")),
        backtest=None,
        settings=settings(),
    )

    symbol = cell(payload, kind="symbol", scope="AAA")
    assert symbol["n"] == 74
    assert set(symbol["metrics"]) == {"balanced_accuracy", "brier", "directional_diff"}
    method = cell(payload, kind="analyzer", scope="trend")
    assert set(method["metrics"]) == {"directional_hit_rate", "brier"}
    for found in (symbol, method):
        for metric in found["metrics"].values():
            assert set(metric) == {"value", "ci"}
        assert found["status"] == cell(payload)["status"]
    assert method["metrics"]["brier"]["value"] == pytest.approx(0.3)
    assert 0 < method["metrics"]["directional_hit_rate"]["value"] <= 1


def test_the_same_input_gives_the_same_result() -> None:
    rows = scored_rows(forecasts())

    first = build_scorecard(rows, backtest=None, settings=settings())
    second = build_scorecard(rows, backtest=None, settings=settings())
    other_seed = build_scorecard(rows, backtest=None, settings=settings(seed=SEED + 1))

    assert first == second
    assert first != other_seed


def test_each_horizon_is_scored_apart() -> None:
    frame = forecasts()
    longer = frame.assign(horizon="h20")
    rows = scored_rows(pd.concat([frame, longer], ignore_index=True))

    payload = build_scorecard(rows, backtest=None, settings=settings(horizons={"h5": 5, "h20": 20}))

    assert cell(payload, horizon="h5")["n"] == cell(payload, horizon="h20")["n"] == 148


def test_a_date_value_in_the_payload_is_never_a_date_object() -> None:
    payload = build_scorecard(scored_rows(forecasts()), backtest=None, settings=settings())

    assert not any(isinstance(value, date) for item in payload["cells"] for value in item.values())


def test_the_bootstrap_setting_is_used() -> None:
    rows = scored_rows(forecasts())
    narrow = BootstrapConfig(samples=300, block_multiple=4, confidence=0.5)

    wide = cell(build_scorecard(rows, backtest=None, settings=settings()))
    tight = cell(build_scorecard(rows, backtest=None, settings=settings(bootstrap=narrow)))

    def width(found: dict[str, Any]) -> float:
        low, high = found["metrics"]["brier"]["ci"]
        return float(high - low)

    assert width(tight) < width(wide)
