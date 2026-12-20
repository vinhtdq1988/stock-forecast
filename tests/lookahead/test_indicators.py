"""Test chống nhìn trước tương lai, tự áp dụng cho mọi chỉ báo đã đăng ký."""

import numpy as np
import pandas as pd
import pytest

from stock_analysis.cli.composition import load_builtin_plugins
from stock_analysis.registry import BoundIndicator, default_registry
from tests.helpers.bars import squeeze_breakout

load_builtin_plugins()

IDS = default_registry.ids("indicator")
CUTS = (150, 271, 299)


def bound(indicator_id: str) -> BoundIndicator:
    found = default_registry.create("indicator", indicator_id)
    assert isinstance(found, BoundIndicator)
    return found


def bars() -> pd.DataFrame:
    return squeeze_breakout(300, squeeze=40, after=20)


def test_there_is_at_least_one_indicator() -> None:
    assert IDS, "chưa có chỉ báo nào được đăng ký"


@pytest.mark.parametrize("indicator_id", IDS)
def test_rows_before_min_lookback_are_empty(indicator_id: str) -> None:
    indicator = bound(indicator_id)

    result = indicator.compute(bars())

    assert list(result.columns) == list(indicator.definition.outputs)
    assert result.index.equals(bars().index)
    assert result.iloc[: indicator.min_lookback - 1].isna().all().all()
    assert result.iloc[-1].notna().any()


@pytest.mark.parametrize("indicator_id", IDS)
def test_cutting_the_data_at_t_keeps_the_values_up_to_t(indicator_id: str) -> None:
    indicator = bound(indicator_id)
    full = indicator.compute(bars())

    for cut in CUTS:
        truncated = indicator.compute(bars().iloc[:cut])
        pd.testing.assert_frame_equal(truncated, full.iloc[:cut], check_exact=True)


@pytest.mark.parametrize("indicator_id", IDS)
def test_changing_data_after_t_keeps_the_values_up_to_t(indicator_id: str) -> None:
    indicator = bound(indicator_id)
    full = indicator.compute(bars())
    noise = np.random.default_rng(7)

    for cut in CUTS[:2]:
        changed = bars().astype({"volume": "float64"})
        changed.iloc[cut:] *= noise.uniform(0.5, 1.5, changed.iloc[cut:].shape)
        result = indicator.compute(changed)
        pd.testing.assert_frame_equal(result.iloc[:cut], full.iloc[:cut], check_exact=True)
