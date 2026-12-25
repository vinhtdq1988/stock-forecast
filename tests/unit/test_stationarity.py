"""ADF tự cài: giá trị tính tay và chuỗi có tính chất biết trước."""

import math

import numpy as np
import pytest

from stock_analysis.indicators.stationarity import MACKINNON, adf_statistic, is_stationary


def test_the_mackinnon_critical_values() -> None:
    assert MACKINNON == {"1%": -3.43, "5%": -2.86, "10%": -2.57}


def test_without_lags_it_is_the_t_of_a_simple_regression() -> None:
    values = np.array([1.0, 2.0, 1.5, 2.5, 2.0, 3.0])
    x, y = values[:-1], np.diff(values)
    sxx = ((x - x.mean()) ** 2).sum()
    slope = ((x - x.mean()) * (y - y.mean())).sum() / sxx
    residual = y - y.mean() - slope * (x - x.mean())
    error = math.sqrt((residual**2).sum() / (len(y) - 2) / sxx)

    assert adf_statistic(values, 0) == pytest.approx(slope / error)


def test_a_random_walk_is_not_stationary_and_an_ar1_is() -> None:
    noise = np.random.default_rng(3).normal(size=600)
    walk = np.cumsum(noise)
    ar = np.zeros(600)
    for i in range(1, 600):
        ar[i] = 0.3 * ar[i - 1] + noise[i]

    assert not is_stationary(adf_statistic(walk, 1))
    assert is_stationary(adf_statistic(ar, 1))


def test_too_short_or_constant_is_undecided() -> None:
    assert math.isnan(adf_statistic(np.array([1.0, 2.0]), 1))
    assert math.isnan(adf_statistic(np.ones(50), 1))
    assert not is_stationary(float("nan"))
