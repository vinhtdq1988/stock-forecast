"""Phương pháp cơ bản `fundamental` (F5.10, spec 003, FR-015), chỉ cho khung h20.

Ba thành phần: định giá so với lịch sử của chính mã, tăng trưởng lợi nhuận và hiệu quả vốn (ROE).
Lợi nhuận luôn là tổng bốn quý liền nhau.

Định giá dùng giá điều chỉnh chia lợi nhuận bốn quý. Số này tỷ lệ với P/E khi số cổ phiếu quy đổi
không đổi, nên thứ hạng của nó trong lịch sử không bị lệch vì chia tách hay cổ phiếu thưởng. Khi
công ty phát hành thêm cổ phiếu để huy động vốn thì thứ hạng này chỉ là gần đúng.
"""

from bisect import bisect_right
from collections.abc import Mapping, Sequence
from datetime import date
from typing import Any, ClassVar

import numpy as np

from stock_analysis.config.schema import FundamentalParams
from stock_analysis.core.context import AnalysisContext
from stock_analysis.core.extra_data import (
    QuarterReport,
    known_quarters,
    side,
    trailing_run,
    vote,
)
from stock_analysis.core.models import DataRequirements, Direction, Reason, Signal
from stock_analysis.registry import register_analyzer

_HORIZON = "h20"
_YEAR = 4
_DIGITS = 6
_REASONS: Mapping[tuple[str, Direction], tuple[str, str]] = {
    ("valuation", 1): ("FUND_VALUE_CHEAP", "Định giá thấp so với lịch sử của chính mã"),
    ("valuation", -1): ("FUND_VALUE_EXPENSIVE", "Định giá cao so với lịch sử của chính mã"),
    ("growth", 1): ("FUND_GROWTH_UP", "Lợi nhuận bốn quý tăng so với cùng kỳ"),
    ("growth", -1): ("FUND_GROWTH_DOWN", "Lợi nhuận bốn quý giảm so với cùng kỳ"),
    ("roe", 1): ("FUND_ROE_HIGH", "Hiệu quả vốn cao"),
    ("roe", -1): ("FUND_ROE_LOW", "Hiệu quả vốn thấp"),
}


def _profit(reports: Sequence[QuarterReport]) -> float:
    return float(sum(item.net_profit or 0.0 for item in reports))


@register_analyzer("fundamental")
class FundamentalAnalyzer:
    """Mã thiếu quý, số liệu quá cũ hoặc thiếu vốn chủ sở hữu thì không có tín hiệu."""

    id = "fundamental"
    version = "1"
    Params = FundamentalParams
    needs_extra_data: ClassVar[bool] = True
    REASON_CODES: ClassVar[Mapping[str, Direction]] = {
        code: direction for (_, direction), (code, _) in _REASONS.items()
    }

    def __init__(self, params: FundamentalParams) -> None:
        self.params = params
        self.requires = DataRequirements(min_sessions=params.min_sessions)

    def analyze(self, ctx: AnalysisContext) -> Sequence[Signal]:
        if _HORIZON not in ctx.horizons:
            return []
        run = trailing_run(known_quarters(ctx.extra.reports))
        if len(run) < self.params.min_quarters or self._is_old(run[-1], ctx.as_of):
            return []

        params = self.params
        now, before = _profit(run[-_YEAR:]), _profit(run[-2 * _YEAR : -_YEAR])
        equity = run[-1].equity or 0.0
        metadata: dict[str, Any] = {"quarter": run[-1].quarter}
        parts: dict[str, Direction] = {}
        if (rank := self._valuation_rank(ctx)) is not None:
            metadata["valuation_rank"] = round(rank, _DIGITS)
            # Rẻ là điểm cộng, nên đổi dấu thứ hạng.
            parts["valuation"] = side(-rank, -params.expensive_rank, -params.cheap_rank)
        if before > 0:
            growth = now / before - 1
            metadata["growth"] = round(growth, _DIGITS)
            parts["growth"] = side(growth, -params.growth_edge, params.growth_edge)
        if equity > 0:
            roe = now / equity
            metadata["roe"] = round(roe, _DIGITS)
            parts["roe"] = side(roe, params.roe_low, params.roe_high)
        if not parts:
            return []
        metadata["parts"] = parts
        direction, strength = vote(parts, params.min_score)
        return [
            Signal(
                symbol=ctx.symbol,
                as_of_date=ctx.as_of,
                analyzer_id=self.id,
                analyzer_version=self.version,
                horizon=_HORIZON,
                direction=direction,
                strength=strength,
                confidence=params.base_confidence * len(parts) / 3 if direction else 0.0,
                rationale=tuple(
                    Reason(code=code, text=text)
                    for name, value in parts.items()
                    if direction and value
                    for code, text in (_REASONS[name, value],)
                ),
                metadata=metadata,
            )
        ]

    def _is_old(self, report: QuarterReport, as_of: date) -> bool:
        published = report.report_date
        return published is None or (as_of - published).days > self.params.max_report_age_days

    def _valuation_rank(self, ctx: AnalysisContext) -> float | None:
        """Tỷ lệ phiên có định giá thấp hơn hôm nay; mỗi phiên dùng lợi nhuận đã công bố lúc đó."""
        published = [item for item in ctx.extra.reports if item.report_date is not None]
        days = sorted({item.report_date for item in published if item.report_date is not None})
        profits: list[float] = []
        for day in days:
            run = trailing_run(
                known_quarters(i for i in published if i.report_date and i.report_date <= day)
            )
            profits.append(_profit(run[-_YEAR:]) if len(run) >= _YEAR else 0.0)

        recent = ctx.bars.iloc[-self.params.valuation_sessions :]
        ratios = []
        for day, close in zip(recent["date"].dt.date, recent["close"], strict=True):
            position = bisect_right(days, day) - 1
            profit = profits[position] if position >= 0 else 0.0
            # Lỗ thì tỷ số giá trên lợi nhuận không có nghĩa.
            ratios.append(float(close) / profit if profit > 0 else np.nan)
        values = np.array(ratios)
        known = values[~np.isnan(values)]
        if np.isnan(values[-1]) or len(known) < self.params.min_valuation_sessions:
            return None
        return float((known < values[-1]).mean())
