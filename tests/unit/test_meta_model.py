"""Cách tổng hợp `meta_model` (spec 003, US3)."""

import math
from datetime import date
from typing import Any

import pytest

from stock_analysis.aggregators.meta_model import (
    META_FEATURE_VERSION,
    NO_MODEL,
    MetaModel,
    MetaModelParams,
    meta_names,
    meta_row,
)
from stock_analysis.core.errors import ConfigError, StockAnalysisError
from stock_analysis.core.learned import LearnedParams
from stock_analysis.core.linear_model import LinearModel
from stock_analysis.core.models import REGIMES
from stock_analysis.core.ports import AggregatorExtras
from stock_analysis.registry import default_registry
from tests.helpers.indicators import load_builtin_plugins
from tests.helpers.signals import signal

load_builtin_plugins()
WEIGHTS = {"trend": 1.0, "quant": 1.0}
NAMES = meta_names(sorted(WEIGHTS))


def meta(**changes: Any) -> LinearModel:
    """Chỉ `trend.up` và chế độ biến động mạnh có hệ số."""
    zeros = dict.fromkeys(NAMES, 0.0)
    values: dict[str, Any] = {
        "feature_version": META_FEATURE_VERSION,
        "features": NAMES,
        "means": (0.0,) * len(NAMES),
        "scales": (1.0,) * len(NAMES),
        "intercepts": (0.0, 0.0, 0.0),
        "coefficients": (
            tuple({**zeros, "trend.up": 3.0}.values()),
            tuple({**zeros, "regime.high_vol": 1.0}.values()),
            tuple(zeros.values()),
        ),
        "calibration": {"temperature": 1.0},
        "cutoff": date(2024, 1, 1),
        "trained": (date(2022, 1, 1), date(2023, 1, 1)),
        "calibrated": (date(2023, 2, 1), date(2023, 6, 1)),
        "n_train": 500,
        "n_calibration": 100,
        "seed": 1,
    }
    return LinearModel(**{**values, **changes})


def extras(regime: Any = None, model: LinearModel | None = None) -> AggregatorExtras:
    return AggregatorExtras(
        regime, LearnedParams(weights=WEIGHTS, meta_model=meta() if model is None else model)
    )


def test_the_result_matches_a_calculation_by_hand() -> None:
    # Hướng tăng với độ mạnh × độ tin cậy = 0,5: điểm tăng là 1/3 + 2/3 × 0,5, trừ 1/3 còn 1/3.
    signals = [signal("trend", 1, 1.0, 0.5), signal("quant")]
    aggregator = MetaModel(MetaModelParams())

    found = aggregator.combine(signals, WEIGHTS, extras("high_vol"))

    # Điểm ba lớp: 3 × 1/3 = 1; 1 (chế độ biến động mạnh); 0.
    total = math.e + math.e + 1
    assert (found.p_up, found.p_side, found.p_down) == pytest.approx(
        (math.e / total, math.e / total, 1 / total)
    )
    # `trend` đẩy lớp tăng lên 1/3 × (3 − 3/3) so với trung bình ba lớp; `quant` không có ý kiến.
    assert found.weights == pytest.approx({"trend": 2 / 3, "quant": 0.0})


def test_the_inputs_are_named_and_a_silent_method_is_zero() -> None:
    row = meta_row([signal("trend", -1, 1.0, 1.0)], ["quant", "trend"], "ranging")

    assert dict(zip(NAMES, row, strict=True)) == pytest.approx(
        {
            "quant.up": 0,
            "quant.down": 0,
            "trend.up": -1 / 3,
            "trend.down": 2 / 3,
            **{f"regime.{name}": float(name == "ranging") for name in REGIMES},
        }
    )


@pytest.mark.parametrize("given", [None, AggregatorExtras(), AggregatorExtras("ranging")])
def test_without_an_approved_model_there_is_no_forecast(given: AggregatorExtras | None) -> None:
    aggregator = MetaModel(MetaModelParams())

    assert aggregator.missing(given or AggregatorExtras()) == NO_MODEL
    with pytest.raises(StockAnalysisError, match="chưa có bản nào được duyệt"):
        aggregator.combine([signal("trend")], WEIGHTS, given)
    assert aggregator.missing(extras()) is None


def test_a_model_of_other_methods_is_refused() -> None:
    with pytest.raises(ValueError, match="hãy học lại"):
        MetaModel(MetaModelParams()).combine([signal("trend")], {"trend": 1.0}, extras())


@pytest.mark.parametrize("params", [{"l2": 0}, {"high_volatility": 1.5}, {"unknown": 1}])
def test_wrong_params_are_refused(params: dict[str, Any]) -> None:
    with pytest.raises(ConfigError):
        default_registry.create("aggregator", "meta_model", params)
