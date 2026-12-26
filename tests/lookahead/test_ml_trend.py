"""`ml_trend` có mô hình thì vẫn không nhìn trước tương lai (spec 003, US2)."""

from datetime import timedelta

import numpy as np
import pandas as pd
import pytest

from stock_analysis.analyzers.ml_trend import MlTrendAnalyzer
from stock_analysis.config.schema import MlTrendParams
from stock_analysis.core.context import AnalysisContext
from stock_analysis.core.linear_model import LinearModel
from stock_analysis.core.models import Signal
from stock_analysis.indicators.engine import IndicatorEngine
from tests.helpers.analysis import HORIZONS, price_table
from tests.helpers.bars import rising
from tests.helpers.ml_world import model

CUTS = (130, 200, 280)


@pytest.fixture
def bars() -> pd.DataFrame:
    return price_table(rising(300))


def signals(
    bars: pd.DataFrame, index: pd.DataFrame, position: int, learned: LinearModel
) -> list[Signal]:
    context = AnalysisContext(
        symbol="MBB",
        as_of=bars["date"].iloc[position].date(),
        horizons=HORIZONS,
        bars=bars,
        index_bars=index,
        indicators=IndicatorEngine(),
        models=dict.fromkeys(HORIZONS, learned),
    )
    return list(MlTrendAnalyzer(MlTrendParams()).analyze(context))


@pytest.mark.parametrize("cut", CUTS)
def test_the_future_does_not_change_the_signal(bars: pd.DataFrame, cut: int) -> None:
    learned = model(bars["date"].iloc[0].date())
    usual = signals(bars, bars, cut, learned)
    changed = bars.copy()
    noise = np.random.default_rng(3).uniform(0.5, 1.5, len(bars) - cut - 1)
    for name in ("open", "high", "low", "close"):
        changed.loc[cut + 1 :, name] *= noise

    assert len(usual) == len(HORIZONS)
    assert signals(bars.iloc[: cut + 1], bars.iloc[: cut + 1], cut, learned) == usual
    assert signals(changed, changed, cut, learned) == usual


def test_the_present_does_change_the_signal(bars: pd.DataFrame) -> None:
    """Tự kiểm: nếu phép đổi dữ liệu ở trên không có tác dụng thì test trên vô nghĩa."""
    learned = model(bars["date"].iloc[0].date())
    changed = bars.copy()
    changed.loc[200, ["high", "close"]] *= 1.05

    assert signals(changed, bars, 200, learned) != signals(bars, bars, 200, learned)


def test_a_model_learned_after_the_day_is_not_used(bars: pd.DataFrame) -> None:
    day = bars["date"].iloc[200].date()

    assert signals(bars, bars, 200, model(day + timedelta(days=1))) == []
    assert len(signals(bars, bars, 200, model(day))) == len(HORIZONS)
