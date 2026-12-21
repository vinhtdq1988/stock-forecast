"""Baseline sống chỉ dùng dữ liệu đến ngày dự báo *t* (cùng kiểu `test_analyzers.py`).

Cắt dữ liệu sau *t*, hoặc đổi giá và thêm sự kiện sau *t*, không được làm đổi baseline tại *t*.
"""

import pandas as pd
import pytest

from stock_analysis.backtest.forward import live_baselines
from stock_analysis.core.models import CorporateAction
from stock_analysis.indicators.engine import IndicatorEngine
from tests.helpers.backtest_world import calendar
from tests.unit.test_forward_scoring import DAYS, SETTINGS, T, stepped, table


def baselines(bars: pd.DataFrame, actions: tuple[CorporateAction, ...] = ()):
    return live_baselines(
        bars,
        actions,
        symbol="AAA",
        as_of=T,
        horizon="h2",
        horizon_sessions=2,
        settings=SETTINGS,
        calendar=calendar(),
        indicators=IndicatorEngine(),
    )


def test_cutting_the_data_after_t_does_not_change_the_baselines() -> None:
    full = table(stepped())
    cut = full[full["date"] <= pd.Timestamp(T)]

    assert baselines(full) == baselines(cut)


@pytest.mark.parametrize("factor", [0.1, 3.0])
def test_changing_prices_after_t_does_not_change_the_baselines(factor: float) -> None:
    full = table(stepped())
    changed = full.copy()
    later = changed["date"] > pd.Timestamp(T)
    for column in ("open", "high", "low", "close"):
        changed.loc[later, column] = changed.loc[later, column] * factor

    assert baselines(changed) == baselines(full)


def test_an_event_after_t_does_not_change_the_baselines() -> None:
    full = table(stepped())
    future = CorporateAction(
        symbol="AAA", ex_date=DAYS[40], type="stock_dividend", ratio=0.5, source="manual"
    )

    assert baselines(full, (future,)) == baselines(full)


def test_an_event_on_or_before_t_is_used() -> None:
    closes = [100.0] * 25 + [50.0] * 35
    early = CorporateAction(
        symbol="AAA", ex_date=DAYS[25], type="stock_dividend", ratio=1.0, source="manual"
    )

    with_event = baselines(table(closes), (early,))
    without = baselines(table(closes))

    # Không có sự kiện, bước giảm giá 50% ở vị trí 25 thành nhãn `DOWN`; có sự kiện thì không.
    assert with_event.majority == "SIDEWAYS"
    assert with_event != without
