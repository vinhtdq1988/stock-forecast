"""`AnalysisContext`: chỉ thấy dữ liệu đến `as_of`."""

from datetime import date

import pandas as pd
import pytest

from stock_analysis.core.context import AnalysisContext
from stock_analysis.core.errors import LookAheadError
from stock_analysis.core.models import CorporateAction
from stock_analysis.indicators.engine import IndicatorEngine
from tests.helpers.analysis import price_table
from tests.helpers.bars import rising
from tests.helpers.indicators import load_builtin_plugins

load_builtin_plugins()

BARS = price_table(rising(120))
DAYS = [day.date() for day in BARS["date"]]
AS_OF = DAYS[79]


def split(day: date) -> CorporateAction:
    return CorporateAction(symbol="MBB", ex_date=day, type="split", ratio=1.0, source="manual")


def context(actions: tuple[CorporateAction, ...] = (), as_of: date = AS_OF) -> AnalysisContext:
    return AnalysisContext.from_raw(
        symbol="MBB",
        as_of=as_of,
        horizons=("h5", "h20"),
        bars=BARS,
        actions=actions,
        index_bars=BARS,
        indicators=IndicatorEngine(),
    )


def test_every_view_ends_at_as_of() -> None:
    built = context()

    assert built.bars["date"].max().date() == AS_OF
    assert built.index_bars["date"].max().date() == AS_OF
    assert len(built.bars) == len(built.indicator("sma", n=10)) == 80
    assert built.bar(DAYS[10])["close"] == BARS["close"].iloc[10]


@pytest.mark.parametrize("read", ["bar", "index_bar"])
def test_reading_after_as_of_is_an_error(read: str) -> None:
    with pytest.raises(LookAheadError):
        getattr(context(), read)(DAYS[80])


def test_a_day_without_a_price_is_a_key_error() -> None:
    with pytest.raises(KeyError):
        context().bar(date(2019, 1, 1))


def test_prices_are_adjusted_only_with_events_up_to_as_of() -> None:
    past, future = split(DAYS[40]), split(DAYS[100])

    built = context((past, future))

    # Chia tách 1 thành 2 làm giá trước ngày đó còn một nửa; sự kiện tương lai không tính.
    assert built.bar(DAYS[10])["close"] == pytest.approx(BARS["close"].iloc[10] / 2)
    assert built.bar(DAYS[60])["close"] == pytest.approx(BARS["close"].iloc[60])


def test_changing_what_a_method_receives_does_not_change_the_context() -> None:
    built = context()

    bars = built.bars
    bars.loc[bars.index[-1], "close"] = -1.0
    values = built.indicator("sma", n=10)
    values.iloc[-1, 0] = -1.0

    assert built.bars["close"].iloc[-1] > 0
    assert built.indicator("sma", n=10).iloc[-1, 0] > 0
    pd.testing.assert_frame_equal(built.bars, context().bars)
