"""Phương pháp `fundamental` (spec 003, US4, FR-015)."""

from dataclasses import replace
from datetime import timedelta

import pandas as pd
import pytest

from stock_analysis.analyzers.fundamental import FundamentalAnalyzer
from stock_analysis.config.schema import FundamentalParams
from stock_analysis.core.context import AnalysisContext
from stock_analysis.core.extra_data import ExtraData, QuarterReport
from stock_analysis.core.models import Signal
from stock_analysis.indicators.engine import IndicatorEngine
from tests.helpers.analysis import HORIZONS, price_table
from tests.helpers.bars import falling, rising
from tests.helpers.extra_data import reports

UP = price_table(rising(300))
DOWN = price_table(falling(300))
DAYS = [day.date() for day in UP["date"]]
AS_OF = DAYS[-1]
YEAR = AS_OF.year - 3


def known(profits: list[float], equity: float = 1000.0) -> tuple[QuarterReport, ...]:
    """Các quý liền nhau, quý cuối công bố đúng ngày phân tích.

    Mọi quý trừ quý cuối được công bố từ trước chuỗi giá, để lợi nhuận bốn quý chỉ đổi một lần.
    """
    found = reports(YEAR, profits, equity=equity)
    early = DAYS[0] - timedelta(days=400)
    moved = [
        replace(item, report_date=early + timedelta(days=number))
        for number, item in enumerate(found)
    ]
    return (*moved[:-1], replace(moved[-1], report_date=AS_OF))


def analyze(
    found: tuple[QuarterReport, ...],
    bars: pd.DataFrame = UP,
    horizons: tuple[str, ...] = HORIZONS,
) -> list[Signal]:
    context = AnalysisContext(
        symbol="MBB",
        as_of=AS_OF,
        horizons=horizons,
        bars=bars,
        index_bars=bars,
        indicators=IndicatorEngine(),
        extra=ExtraData(reports=found),
    )
    return list(FundamentalAnalyzer(FundamentalParams()).analyze(context))


def codes(signal: Signal) -> list[str]:
    return [reason.code for reason in signal.rationale]


def test_only_h20_gets_a_signal() -> None:
    found = known([10.0] * 7 + [40.0])

    assert [item.horizon for item in analyze(found)] == ["h20"]
    assert analyze(found, horizons=("h5",)) == []


def test_growth_and_return_on_equity_match_the_hand_calculation() -> None:
    # Bốn quý trước: 40; bốn quý gần nhất: 10 + 10 + 10 + 40 = 70. Tăng 75%; 70 / 350 = 20%.
    [item] = analyze(known([10.0] * 7 + [40.0], equity=350.0))

    assert item.metadata["growth"] == pytest.approx(0.75)
    assert item.metadata["roe"] == pytest.approx(0.20)
    assert item.metadata["parts"]["growth"] == 1
    assert item.metadata["parts"]["roe"] == 1


def test_valuation_is_the_rank_of_the_current_ratio_in_its_own_history() -> None:
    # Lợi nhuận không đổi nên định giá đi theo giá: giá tăng đều thì hôm nay đắt nhất.
    flat = known([10.0] * 8)

    [dear] = analyze(flat, UP)
    [cheap] = analyze(flat, DOWN)

    # 299 trong 300 phiên rẻ hơn hôm nay.
    assert dear.metadata["valuation_rank"] == pytest.approx(299 / 300, abs=1e-6)
    assert dear.metadata["parts"]["valuation"] == -1
    assert cheap.metadata["valuation_rank"] == 0
    assert cheap.metadata["parts"]["valuation"] == 1


def test_good_figures_at_a_low_price_lean_up_and_the_opposite_leans_down() -> None:
    [good] = analyze(known([10.0] * 7 + [40.0], equity=350.0), DOWN)
    [bad] = analyze(known([10.0] * 7 + [1.0], equity=1000.0), UP)

    assert (good.direction, good.strength, good.confidence) == (1, 1.0, 0.5)
    assert codes(good) == ["FUND_VALUE_CHEAP", "FUND_GROWTH_UP", "FUND_ROE_HIGH"]
    assert (bad.direction, bad.strength) == (-1, 1.0)
    assert codes(bad) == ["FUND_VALUE_EXPENSIVE", "FUND_GROWTH_DOWN", "FUND_ROE_LOW"]


def test_a_loss_has_no_price_ratio_but_still_counts_against_the_symbol() -> None:
    [item] = analyze(known([10.0] * 7 + [-100.0]))

    assert "valuation" not in item.metadata["parts"]
    assert item.direction == -1


def test_a_symbol_with_little_old_or_broken_data_is_left_out() -> None:
    full = known([10.0] * 8)

    assert analyze(()) == []
    assert analyze(full[1:]) == []
    # Thiếu một quý ở giữa thì không còn tám quý liền nhau.
    assert analyze((*full[:4], *full[5:])) == []
    old = tuple(replace(item, report_date=DAYS[0] - timedelta(days=300)) for item in full)
    assert analyze(old) == []
    no_equity = (*full[:-1], replace(full[-1], equity=None))
    assert analyze(no_equity) == []
