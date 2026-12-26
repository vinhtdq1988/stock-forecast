"""Dữ liệu bổ sung chỉ được thấy từ ngày công bố (spec 003, US4, tiêu chí 1)."""

from dataclasses import replace
from datetime import date, timedelta
from typing import Any

import pytest

from stock_analysis.analyzers.fundamental import FundamentalAnalyzer
from stock_analysis.analyzers.market_context import MarketContextAnalyzer
from stock_analysis.config.schema import FundamentalParams, MarketContextParams
from stock_analysis.core.context import AnalysisContext
from stock_analysis.core.extra_data import ExtraData, cut_extra, known_quarters
from stock_analysis.indicators.engine import IndicatorEngine
from tests.helpers.analysis import HORIZONS, price_table
from tests.helpers.bars import rising
from tests.helpers.extra_data import full_extra

BARS = price_table(rising(300))
DAYS = [day.date() for day in BARS["date"]]
AS_OF = DAYS[270]
EXTRA = full_extra(DAYS)


def context(extra: ExtraData) -> AnalysisContext:
    return AnalysisContext(
        symbol="MBB",
        as_of=AS_OF,
        horizons=HORIZONS,
        bars=BARS,
        index_bars=BARS,
        indicators=IndicatorEngine(),
        extra=extra,
    )


def signals(extra: ExtraData) -> list[dict[str, Any]]:
    found = [
        *MarketContextAnalyzer(MarketContextParams()).analyze(context(extra)),
        *FundamentalAnalyzer(FundamentalParams()).analyze(context(extra)),
    ]
    assert {item.analyzer_id for item in found} == {"market_context", "fundamental"}
    return [item.model_dump(mode="json") for item in found]


def test_the_context_hides_everything_after_the_analysis_day() -> None:
    seen = context(EXTRA).extra

    assert max(item.day for item in seen.flows) == AS_OF
    assert max(item.day for item in seen.breadth) == AS_OF
    assert all(item.report_date is not None and item.report_date <= AS_OF for item in seen.reports)
    assert len(seen.reports) < len(EXTRA.reports)


def test_a_report_is_visible_from_its_publication_day_not_from_the_end_of_the_quarter() -> None:
    report = EXTRA.reports[0]
    published = report.report_date
    assert published is not None
    only = ExtraData(reports=(report,))

    assert cut_extra(only, published - timedelta(days=1)).reports == ()
    assert cut_extra(only, published).reports == (report,)


def test_changing_the_future_does_not_change_the_signal() -> None:
    noisy = ExtraData(
        flows=tuple(replace(i, foreign_net=-9e15) if i.day > AS_OF else i for i in EXTRA.flows),
        breadth=tuple(replace(i, advancing=1) if i.day > AS_OF else i for i in EXTRA.breadth),
        reports=tuple(
            replace(i, net_profit=-1e9) if (i.report_date or date.min) > AS_OF else i
            for i in EXTRA.reports
        ),
    )

    assert noisy != EXTRA
    assert signals(noisy) == signals(EXTRA) == signals(cut_extra(EXTRA, AS_OF))


def test_a_later_revision_does_not_change_an_old_day() -> None:
    known = cut_extra(EXTRA, AS_OF).reports[-1]
    revised = replace(known, report_date=AS_OF + timedelta(days=1), net_profit=-500.0)
    extra = replace(EXTRA, reports=(*EXTRA.reports, revised))

    assert signals(extra) == signals(EXTRA)
    # Từ ngày công bố bản sửa thì bản mới được dùng.
    later = known_quarters(cut_extra(extra, AS_OF + timedelta(days=1)).reports)
    assert revised in later
    assert known not in later


@pytest.mark.parametrize("cutoff", [AS_OF, DAYS[290]])
def test_cutting_early_at_a_later_day_keeps_the_older_versions(cutoff: date) -> None:
    """Backtest cắt trước tại ngày cuối vùng dữ liệu; bản cũ vẫn phải còn cho các ngày trước đó."""
    known = cut_extra(EXTRA, AS_OF).reports[-1]
    revised = replace(known, report_date=AS_OF + timedelta(days=1), net_profit=-500.0)
    extra = replace(EXTRA, reports=(*EXTRA.reports, revised))

    assert signals(cut_extra(extra, cutoff)) == signals(EXTRA)
