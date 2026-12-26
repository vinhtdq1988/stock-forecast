"""Phương pháp `market_context` (spec 003, US4, FR-014)."""

from datetime import date

import pandas as pd
import pytest

from stock_analysis.analyzers.market_context import MarketContextAnalyzer
from stock_analysis.config.schema import MarketContextParams
from stock_analysis.core.context import AnalysisContext
from stock_analysis.core.extra_data import ExtraData
from stock_analysis.core.models import Signal
from stock_analysis.indicators.engine import IndicatorEngine
from tests.helpers.analysis import HORIZONS, price_table
from tests.helpers.bars import falling, rising, sideways
from tests.helpers.extra_data import breadth, flows

STOCK = price_table(sideways(300))
DAYS = [day.date() for day in STOCK["date"]]
NO_INDEX = STOCK.iloc[:0]


def analyze(
    index: pd.DataFrame, extra: ExtraData | None = None, **params: float
) -> dict[str, Signal]:
    context = AnalysisContext(
        symbol="MBB",
        as_of=DAYS[-1],
        horizons=HORIZONS,
        bars=STOCK,
        index_bars=index,
        indicators=IndicatorEngine(),
        extra=extra,
    )
    found = MarketContextAnalyzer(MarketContextParams.model_validate(params)).analyze(context)
    return {item.horizon: item for item in found}


def codes(signal: Signal) -> list[str]:
    return [reason.code for reason in signal.rationale]


def test_a_rising_index_alone_leans_up_for_every_horizon() -> None:
    found = analyze(price_table(rising(300)))

    assert set(found) == set(HORIZONS)
    for item in found.values():
        assert (item.direction, item.strength) == (1, 1.0)
        assert codes(item) == ["MARKET_INDEX_UP"]
        # Chỉ có một trong ba thành phần: 0,5 × 1/3.
        assert item.confidence == pytest.approx(0.5 / 3)


def test_a_falling_index_leans_down() -> None:
    item = analyze(price_table(falling(300)))["h5"]

    assert item.direction == -1
    assert codes(item) == ["MARKET_INDEX_DOWN"]


def test_the_three_parts_are_averaged() -> None:
    extra = ExtraData(flows=flows(DAYS, -1e15), breadth=breadth(DAYS, 300, 100))

    item = analyze(price_table(rising(300)), extra)["h20"]

    # (+1 +1 −1) / 3 = 1/3 chưa tới ngưỡng 0,5 nên không nghiêng về hướng nào.
    assert (item.direction, item.strength, item.confidence) == (0, 0.0, 0.0)
    assert item.metadata["parts"] == {"index": 1, "breadth": 1, "foreign": -1}


def test_foreign_flow_is_accumulated_and_compared_with_the_traded_value() -> None:
    last = STOCK.iloc[-20:]
    value = float((last["close"] * last["volume"]).sum())
    # Mua ròng mỗi phiên bằng 3% giá trị giao dịch trung bình: vượt ngưỡng 2%.
    enough = ExtraData(flows=flows(DAYS[-20:], 0.03 * value / 20))
    little = ExtraData(flows=flows(DAYS[-20:], 0.01 * value / 20))

    found = analyze(NO_INDEX, enough)["h5"]
    assert codes(found) == ["MARKET_FOREIGN_UP"]
    assert found.metadata["foreign_ratio"] == pytest.approx(0.03)
    assert analyze(NO_INDEX, little)["h5"].direction == 0


def test_missing_parts_are_dropped_and_nothing_at_all_gives_no_signal() -> None:
    assert analyze(NO_INDEX) == {}
    assert analyze(NO_INDEX, ExtraData()) == {}
    only = analyze(NO_INDEX, ExtraData(breadth=breadth(DAYS, 100, 300)))["h5"]
    assert codes(only) == ["MARKET_BREADTH_DOWN"]
    assert only.metadata["parts"] == {"breadth": -1}


def test_breadth_of_a_handful_of_symbols_is_never_used() -> None:
    """Tiêu chí US3-6: 5 mã pilot không phải độ rộng thị trường."""
    assert analyze(NO_INDEX, ExtraData(breadth=breadth(DAYS, 5, 0))) == {}


@pytest.mark.parametrize("days", [DAYS[:200], DAYS[-3:]])
def test_old_or_sparse_data_is_not_used(days: list[date]) -> None:
    extra = ExtraData(flows=flows(days, 1e15), breadth=breadth(days, 300, 100))

    assert analyze(NO_INDEX, extra) == {}
