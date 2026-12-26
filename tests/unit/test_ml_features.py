"""Đặc trưng của mô hình học máy (spec 003, US2)."""

import math

import numpy as np
import pandas as pd
import pytest

from stock_analysis.core.ml_features import FEATURES, LOOKBACK, feature_matrix, latest_features
from tests.helpers.analysis import price_table
from tests.helpers.bars import constant_price, rising, sideways

BARS = price_table(sideways(200))
INDEX = price_table(rising(200))


def test_features_are_ratios_that_ignore_the_price_and_volume_scale() -> None:
    scaled = BARS.copy()
    for name in ("open", "high", "low", "close"):
        scaled[name] *= 0.37
    scaled["volume"] = scaled["volume"] * 4

    found = feature_matrix(scaled, INDEX)

    np.testing.assert_allclose(found, feature_matrix(BARS, INDEX), rtol=1e-9, atol=1e-12)


def test_a_hand_computed_row() -> None:
    row = dict(zip(FEATURES, feature_matrix(BARS, INDEX)[-1], strict=True))
    close, index = BARS["close"].to_numpy(), INDEX["close"].to_numpy()
    own, market = math.log(close[-1] / close[-21]), math.log(index[-1] / index[-21])
    low, high = BARS["low"].iloc[-20:].min(), BARS["high"].iloc[-20:].max()

    assert row["return_20"] == pytest.approx(own)
    assert row["index_return_20"] == pytest.approx(market)
    assert row["relative_20"] == pytest.approx(own - market)
    assert row["gap_mean_50"] == pytest.approx(close[-1] / close[-50:].mean() - 1)
    assert row["range_position_20"] == pytest.approx((close[-1] - low) / (high - low) - 0.5)


def test_too_little_history_is_reported_as_missing() -> None:
    found = feature_matrix(BARS, INDEX)

    assert np.isnan(found[: LOOKBACK - 1]).any(axis=1).all()
    assert np.isfinite(found[LOOKBACK - 1 :]).all()
    assert latest_features(BARS.iloc[: LOOKBACK - 1], INDEX) is None
    assert latest_features(BARS, INDEX.iloc[:0]) is None


def test_a_flat_price_has_finite_features() -> None:
    assert latest_features(price_table(constant_price(200)), INDEX) is not None


@pytest.mark.parametrize("position", [LOOKBACK, 100, 200])
def test_the_forecast_uses_the_same_numbers_as_the_training_table(position: int) -> None:
    table = feature_matrix(BARS, INDEX)

    # Lúc dự báo chỉ có dữ liệu đến ngày đó; chỉ số có thể dài hơn vẫn không được dùng tới.
    assert latest_features(BARS.iloc[:position], INDEX) == tuple(table[position - 1])


def test_an_index_with_a_missing_day_uses_its_last_known_value() -> None:
    gap = pd.concat([INDEX.iloc[:149], INDEX.iloc[150:]])

    found = feature_matrix(BARS, gap)

    assert np.isfinite(found[149:]).all()
