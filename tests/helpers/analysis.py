"""Dựng đầu vào của phần phân tích từ chuỗi giá giả."""

import pandas as pd

from stock_analysis.core.context import AnalysisContext
from stock_analysis.indicators.engine import IndicatorEngine

HORIZONS = ("h5", "h20")


def price_table(bars: pd.DataFrame) -> pd.DataFrame:
    """Đổi chuỗi của `tests.helpers.bars` thành bảng giá có cột `date`."""
    return bars.reset_index()


def context_at(bars: pd.DataFrame, position: int = -1, *, symbol: str = "MBB") -> AnalysisContext:
    """Ngữ cảnh tại dòng `position` của một chuỗi giá giả, không có sự kiện."""
    table = price_table(bars)
    return AnalysisContext(
        symbol=symbol,
        as_of=table["date"].iloc[position].date(),
        horizons=HORIZONS,
        bars=table,
        index_bars=table,
        indicators=IndicatorEngine(),
    )
