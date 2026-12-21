"""`symbol_label_codes` cho đúng chuỗi nhãn của đoạn dựng nhãn cũ trong engine backtest."""

from collections.abc import Iterator
from datetime import date

import numpy as np
import pandas as pd
import pytest

from stock_analysis.backtest.label_series import symbol_label_codes
from stock_analysis.backtest.training import label_codes
from stock_analysis.cli.composition import forecast_model_factory
from stock_analysis.core.adjustment.series import adjust_series
from stock_analysis.core.labels import make_labels
from tests.helpers.backtest_world import BacktestWorld, calendar, create_backtest_world

CUTOFF = date(2020, 2, 28)
HISTORY_START = date(2019, 1, 1)


@pytest.fixture(scope="module")
def world(tmp_path_factory: pytest.TempPathFactory) -> Iterator[BacktestWorld]:
    found = create_backtest_world(tmp_path_factory.mktemp("labelseries") / "world")
    yield found
    found.repository.close()


def test_the_series_equals_the_old_engine_block(world: BacktestWorld) -> None:
    model = forecast_model_factory(world.config)()
    bars = world.repository.load_bars("AAA")
    actions = tuple(world.repository.load_actions("AAA"))
    history = bars[bars["date"] >= pd.Timestamp(HISTORY_START)]

    # Đoạn cũ trong `engine._symbol_rows`.
    adjusted = adjust_series(history, actions, as_of=CUTOFF)
    atr = model.indicators.compute("AAA", "atr", adjusted, n=14)["atr"]
    sessions = calendar().trading_days(
        max(HISTORY_START, calendar().valid_from), min(CUTOFF, calendar().valid_through)
    )
    adjusted_days = list(adjusted["date"].dt.date)
    expected = {
        horizon: label_codes(
            make_labels(adjusted, horizon, labels=model.labels, calendar=calendar(), atr14=atr),
            adjusted_days,
            sessions,
        )
        for horizon in model.labels.horizons
    }

    found = symbol_label_codes(
        history,
        actions,
        symbol="AAA",
        cutoff=CUTOFF,
        history_start=HISTORY_START,
        labels=model.labels,
        indicators=model.indicators,
        calendar=calendar(),
    )

    assert found.sessions == sessions
    assert list(found.codes) == list(expected)
    for horizon, codes in expected.items():
        assert found.codes[horizon].dtype == codes.dtype
        np.testing.assert_array_equal(found.codes[horizon], codes)
    assert {int(v) for v in np.concatenate(list(found.codes.values()))} >= {0, 1, 2}


def test_a_later_cutoff_only_adds_labels_at_the_end(world: BacktestWorld) -> None:
    model = forecast_model_factory(world.config)()
    bars = world.repository.load_bars("AAA")
    history = bars[bars["date"] >= pd.Timestamp(HISTORY_START)]
    cut = history[history["date"] <= pd.Timestamp(CUTOFF)]

    def build(table: pd.DataFrame, cutoff: date):
        return symbol_label_codes(
            table,
            (),
            symbol="AAA",
            cutoff=cutoff,
            history_start=HISTORY_START,
            labels=model.labels,
            indicators=model.indicators,
            calendar=calendar(),
        )

    short = build(cut, CUTOFF)
    # Nhãn của một phiên chỉ phụ thuộc giá đến phiên đích: dữ liệu cắt sớm không có nhãn cuối kỳ.
    assert (short.codes["h5"][-5:] == -1).all()
