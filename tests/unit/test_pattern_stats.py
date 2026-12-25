"""Thống kê từng mô hình nến (`pattern_stats`, FR-028): số liệu tính tay và kiểm định."""

from datetime import date, timedelta
from typing import Any

import numpy as np
import pandas as pd
import pytest

from stock_analysis.backtest.pattern_stats import pattern_stats, pending_tests
from stock_analysis.config.schema import BootstrapConfig, SignificanceConfig

BOOTSTRAP = BootstrapConfig(samples=200, block_multiple=4, confidence=0.95)
DIRECTIONS = {"UP": 1, "DOWN": -1, "NONE": 0}


def table(returns: dict[str, list[float]], tags: dict[tuple[str, int], str]) -> pd.DataFrame:
    start = date(2020, 1, 1)
    rows = [
        {
            "symbol": symbol,
            "horizon": "h1",
            "as_of_date": start + timedelta(days=day),
            "analyzer_id": "patterns",
            "tags": tags.get((symbol, day), ""),
            "fwd_return": value,
        }
        for symbol, values in returns.items()
        for day, value in enumerate(values)
    ]
    return pd.DataFrame(rows)


def stats(signals: pd.DataFrame, *, min_occurrences: int = 1) -> dict[str, Any]:
    found = pattern_stats(
        signals,
        directions=DIRECTIONS,
        horizon_sessions={"h1": 1},
        bootstrap=BOOTSTRAP,
        significance=SignificanceConfig(min_occurrences=min_occurrences, permutations=500),
        seed=7,
    )
    return dict(found["h1"])


def test_the_numbers_match_a_hand_computed_example() -> None:
    signals = table(
        {"AAA": [0.02, -0.01, 0.03, -0.04]},
        {("AAA", 0): "UP,DOWN", ("AAA", 1): "DOWN", ("AAA", 2): "UP,NONE"},
    )

    found = stats(signals)

    up = found["UP"]
    assert up["occurrences"] == 2
    assert up["hit_rate"] == 1.0
    assert up["mean_return"] == pytest.approx(0.025)
    assert up["excess"] == pytest.approx(0.025)  # nền: trung bình mọi ngày bằng 0
    assert up["ci"][0] <= up["excess"] <= up["ci"][1]
    down = found["DOWN"]
    assert down["hit_rate"] == 0.5
    assert down["mean_return"] == pytest.approx(-0.005)
    assert down["excess"] == pytest.approx(-0.005)
    # Mô hình không có hướng chỉ được đếm.
    assert found["NONE"]["occurrences"] == 1
    assert found["NONE"]["p"] is None


def test_the_excess_is_measured_against_the_mean_of_every_day() -> None:
    # Nền: (0,02 − 0,01 + 0,03 + 0,04) / 4 = 0,02; mô hình xuất hiện ở ngày có lợi suất 0,03.
    found = stats(table({"AAA": [0.02, -0.01, 0.03, 0.04]}, {("AAA", 2): "UP,DOWN"}))

    assert found["UP"]["excess"] == pytest.approx(0.01)
    assert found["DOWN"]["excess"] == pytest.approx(-0.01)


def test_a_day_without_a_forward_return_is_not_counted() -> None:
    signals = table({"AAA": [0.02, np.nan]}, {("AAA", 0): "UP", ("AAA", 1): "UP"})

    assert stats(signals)["UP"]["occurrences"] == 1


def noise(seed: int) -> tuple[dict[str, list[float]], dict[tuple[str, int], str]]:
    generator = np.random.default_rng(seed)
    returns = {s: list(generator.normal(0, 0.01, 300)) for s in ("AAA", "BBB")}
    tags = {(s, int(d)): "UP" for s in returns for d in generator.choice(300, 40, replace=False)}
    return returns, tags


def test_a_random_pattern_is_not_significant() -> None:
    values = [stats(table(*noise(seed)))["UP"]["p"] for seed in range(20)]

    assert sum(p < 0.05 for p in values) <= 4


def test_a_pattern_with_a_planted_edge_has_a_small_p() -> None:
    returns, tags = noise(1)
    for symbol, day in tags:
        returns[symbol][day] += 0.02

    found = stats(table(returns, tags))["UP"]

    assert found["p"] < 0.01
    assert found["ci"][0] > 0


def test_too_few_occurrences_are_reported_and_not_tested() -> None:
    signals = table({"AAA": [0.02, -0.01, 0.03]}, {("AAA", 0): "UP"})
    found = pattern_stats(
        signals,
        directions=DIRECTIONS,
        horizon_sessions={"h1": 1},
        bootstrap=BOOTSTRAP,
        significance=SignificanceConfig(min_occurrences=2, permutations=100),
        seed=7,
    )

    assert found["h1"]["UP"]["enough"] is False
    assert found["h1"]["UP"]["p"] is None
    assert pending_tests(found) == []


def test_only_entries_with_a_p_are_tests() -> None:
    signals = table({"AAA": [0.02, -0.01, 0.03]}, {("AAA", 0): "UP,NONE"})
    found = pattern_stats(
        signals,
        directions=DIRECTIONS,
        horizon_sessions={"h1": 1},
        bootstrap=BOOTSTRAP,
        significance=SignificanceConfig(min_occurrences=1, permutations=100),
        seed=7,
    )

    assert pending_tests(found) == [found["h1"]["UP"]]
