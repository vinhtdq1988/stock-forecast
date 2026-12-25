"""Hàm hai chuỗi: ngày chung, so với `numpy.corrcoef` và phép cắt dữ liệu."""

import numpy as np
import pandas as pd
import pytest

from stock_analysis.indicators import relative


def table(days: list[str], close: list[float]) -> pd.DataFrame:
    return pd.DataFrame({"date": pd.to_datetime(days), "close": close})


def test_only_common_days_without_filling() -> None:
    left = table(["2024-01-02", "2024-01-03", "2024-01-04"], [1, 2, 3])
    right = table(["2024-01-02", "2024-01-04", "2024-01-05"], [10, 30, 50])

    joined = relative.align_on_common_days(left, right)

    assert joined["close"].tolist() == [1, 3]
    assert joined["other"].tolist() == [10, 30]


def test_strength_beta_and_correlation() -> None:
    generator = np.random.default_rng(2)
    other = 100 * np.exp(np.cumsum(generator.normal(0, 0.01, 40)))
    close = 50 * np.exp(np.cumsum(generator.normal(0, 0.02, 40)))
    own, ref = np.diff(np.log(close[-21:])), np.diff(np.log(other[-21:]))

    assert relative.relative_strength(close, other, 20) == pytest.approx(
        (close[-1] / close[-21]) / (other[-1] / other[-21]) - 1
    )
    assert relative.rolling_corr(close, other, 20) == pytest.approx(np.corrcoef(own, ref)[0, 1])
    assert relative.rolling_beta(close, other, 20) == pytest.approx(
        np.cov(own, ref)[0, 1] / np.var(ref, ddof=1)
    )


def test_data_after_t_does_not_change_the_value_at_t() -> None:
    days = [str(day.date()) for day in pd.bdate_range("2024-01-01", periods=30)]
    left = table(days, list(np.linspace(10, 20, 30)))
    right = table(days, list(np.linspace(100, 130, 30) ** 1.01))
    changed = left.copy()
    changed.loc[20:, "close"] *= 3

    def at_t(frame: pd.DataFrame) -> float:
        joined = relative.align_on_common_days(frame.iloc[:20], right.iloc[:20])
        return relative.rolling_beta(joined["close"].to_numpy(), joined["other"].to_numpy(), 10)

    assert at_t(left) == at_t(changed)
