"""Học trọng số riêng từng chế độ thị trường (spec 003, US3)."""

from typing import Any

import numpy as np
import pandas as pd
import pytest

from stock_analysis.aggregators.regime_weighted import RegimeWeighted, RegimeWeightedParams
from stock_analysis.backtest.refit import RefitResult
from stock_analysis.core.regime import RegimeHistory
from tests.helpers.learning import HORIZONS, SESSIONS, day, learn, learning, tables

# Phiên chẵn là chế độ tăng, phiên lẻ là giảm, riêng 20 phiên đầu là đi ngang.
NAMES: list[Any] = ["trending_up", "trending_down"] * 450
NAMES[:20] = ["ranging"] * 20
REGIMES = RegimeHistory(SESSIONS, NAMES)
AGGREGATOR = RegimeWeighted(RegimeWeightedParams(min_regime_effective=30))


def refit(signals: pd.DataFrame, labels: pd.DataFrame, **changes: Any) -> RefitResult:
    values: dict[str, Any] = {
        "aggregator": AGGREGATOR,
        "regimes": REGIMES,
        "learning": learning(min_effective_samples=30, noninferiority_margin=0.05),
    }
    return learn(signals, labels, **{**values, **changes})


def mixed() -> tuple[pd.DataFrame, pd.DataFrame]:
    """`good` chỉ giỏi trong chế độ tăng, `coin` chỉ giỏi trong chế độ giảm."""
    signals, labels = tables(accuracy={"coin": 0.6, "good": 0.6})
    regime = dict(zip(SESSIONS, NAMES, strict=True))
    strong = {"trending_up": "good", "trending_down": "coin"}
    weak = np.array(
        [
            strong.get(regime[as_of], "good") != name
            for as_of, name in zip(signals["as_of_date"], signals["analyzer_id"], strict=True)
        ]
    )
    rng = np.random.default_rng(2)
    signals.loc[weak, "direction"] = rng.integers(-1, 2, size=int(weak.sum()))
    empty = signals["direction"] == 0
    signals["strength"] = np.where(empty, 0.0, 0.9)
    signals["confidence"] = np.where(empty, 0.0, 0.9)
    return signals, labels


def test_each_regime_learns_its_own_weights() -> None:
    result = refit(*mixed())

    assert result.state is not None, result.detail
    found = result.state.params["h5"].regime_weights
    assert found is not None
    assert found["trending_up"]["good"] > found["trending_up"]["coin"]
    assert found["trending_down"]["coin"] > found["trending_down"]["good"]


def test_a_regime_with_few_samples_is_marked_as_using_the_common_weights() -> None:
    result = refit(*mixed())

    assert result.state is not None
    params = result.state.params["h5"]
    assert params.regime_weights is not None
    assert set(params.regime_weights) == {"trending_up", "trending_down"}
    notes = [note for note in params.notes if "dùng trọng số chung" in note]
    assert any(note.startswith("Chế độ ranging") for note in notes)
    assert any(note.startswith("Chế độ high_vol") for note in notes)


def test_without_any_regime_the_result_is_learned_but_empty() -> None:
    result = refit(*mixed(), regimes=None)

    assert result.state is not None
    assert result.state.params["h5"].regime_weights == {}


def test_in_sample_signals_are_refused() -> None:
    with pytest.raises(ValueError, match="trong mẫu"):
        refit(*mixed(), learned_at={day(200): day(201)})


def test_labels_unknown_at_the_cutoff_change_nothing() -> None:
    signals, labels = mixed()
    changed = labels.copy()
    changed.loc[changed["as_of_date"] > SESSIONS[475 - HORIZONS["h5"]], "actual"] = "UP"

    first, second = refit(signals, labels), refit(signals, changed)

    assert first.state is not None
    assert second.state is not None
    assert first.state.state_id == second.state.state_id
