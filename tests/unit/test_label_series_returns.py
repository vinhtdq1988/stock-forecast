"""`SymbolLabels.returns`: lợi suất tương lai theo phiên và khung, dùng để chấm điểm (không phải
đầu vào của phương pháp nào)."""

import math
from collections.abc import Iterator
from datetime import date

import numpy as np
import pandas as pd
import pytest

from stock_analysis.backtest.label_series import SymbolLabels, symbol_label_codes
from stock_analysis.backtest.training import CLASSES, NO_LABEL
from stock_analysis.cli.composition import forecast_model_factory
from stock_analysis.core.adjustment.series import adjust_series
from tests.helpers.backtest_world import BacktestWorld, calendar, create_backtest_world

CUTOFF = date(2020, 2, 28)
HISTORY_START = date(2019, 1, 1)


@pytest.fixture(scope="module")
def world(tmp_path_factory: pytest.TempPathFactory) -> Iterator[BacktestWorld]:
    found = create_backtest_world(tmp_path_factory.mktemp("labelreturns") / "world")
    yield found
    found.repository.close()


@pytest.fixture(scope="module")
def series(world: BacktestWorld) -> SymbolLabels:
    model = forecast_model_factory(world.config)()
    bars = world.repository.load_bars("AAA")
    history = bars[bars["date"] >= pd.Timestamp(HISTORY_START)]
    return symbol_label_codes(
        history,
        tuple(world.repository.load_actions("AAA")),
        symbol="AAA",
        cutoff=CUTOFF,
        history_start=HISTORY_START,
        labels=model.labels,
        indicators=model.indicators,
        calendar=calendar(),
    )


def test_returns_are_the_future_close_over_the_close_minus_one(
    world: BacktestWorld, series: SymbolLabels
) -> None:
    bars = world.repository.load_bars("AAA")
    history = bars[bars["date"] >= pd.Timestamp(HISTORY_START)]
    adjusted = adjust_series(history, tuple(world.repository.load_actions("AAA")), as_of=CUTOFF)
    close = dict(zip(adjusted["date"].dt.date, adjusted["close"].astype(float), strict=True))
    sessions = series.sessions

    for horizon, count in {"h5": 5, "h20": 20}.items():
        found = series.returns[horizon]
        assert len(found) == len(sessions)
        checked = 0
        for position in range(len(sessions) - count):
            today, target = close.get(sessions[position]), close.get(sessions[position + count])
            if today is None or target is None:
                assert math.isnan(found[position])
                continue
            assert found[position] == pytest.approx(target / today - 1)
            checked += 1
        assert checked > 100


def test_returns_are_nan_when_the_target_session_is_not_there_yet(series: SymbolLabels) -> None:
    assert np.isnan(series.returns["h5"][-5:]).all()
    assert np.isnan(series.returns["h20"][-20:]).all()


def test_the_sign_agrees_with_the_label(series: SymbolLabels) -> None:
    for horizon, codes in series.codes.items():
        found = series.returns[horizon]
        up, down = codes == CLASSES.index("UP"), codes == CLASSES.index("DOWN")
        assert up.any()
        assert down.any()
        assert (found[up] > 0).all()
        assert (found[down] < 0).all()
        labelled = codes != NO_LABEL
        assert not np.isnan(found[labelled]).any()
