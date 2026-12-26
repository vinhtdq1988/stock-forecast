"""Chế độ thị trường của ngày D không phụ thuộc dữ liệu sau D (spec 003, tiêu chí 5 của US3)."""

import numpy as np
import pandas as pd
import pytest

from stock_analysis.core.regime import RegimeParams, detect_regime, regime_history

DAYS = pd.bdate_range("2019-01-01", periods=600)
PARAMS = RegimeParams()


def index(seed: int = 3) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    drift = np.repeat(rng.choice([-0.004, 0.0, 0.004], size=12), 50)
    close = 1000 * np.exp(np.cumsum(drift + rng.normal(0, 0.01, len(DAYS))))
    return pd.DataFrame({"date": DAYS, "close": close})


@pytest.mark.parametrize("position", [280, 350, 420, 520, 598])
def test_later_data_never_changes_the_regime_of_a_day(position: int) -> None:
    bars, day = index(), DAYS[position].date()
    known = bars.iloc[: position + 1]
    changed = bars.copy()
    changed.loc[position + 1 :, "close"] *= 3

    expected = detect_regime(known, day, PARAMS)

    assert expected is not None
    for table in (bars, changed):
        assert detect_regime(table, day, PARAMS) == expected
        assert regime_history(table, PARAMS).at(day) == expected
