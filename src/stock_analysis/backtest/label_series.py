"""Chuỗi nhãn theo phiên của một mã, dùng chung cho backtest và chấm điểm thật (F7.01, F7.03).

Giá được điều chỉnh bằng sự kiện có `ex_date` không sau `cutoff` (không đọc bảng
`adjusted_bars`), nên nhãn của mọi phiên chỉ phụ thuộc dữ liệu đến `cutoff`.
"""

from collections.abc import Collection
from dataclasses import dataclass
from datetime import date

import numpy as np
import pandas as pd

from stock_analysis.backtest.training import label_codes
from stock_analysis.config.schema import LabelsConfig
from stock_analysis.core.adjustment.series import adjust_series
from stock_analysis.core.calendar import TradingCalendar
from stock_analysis.core.context import IndicatorProvider
from stock_analysis.core.labels import make_labels
from stock_analysis.core.models import CorporateAction

# Số phiên của ATR dùng cho ngưỡng nhãn (F6.01).
ATR_SESSIONS = 14


@dataclass(frozen=True)
class SymbolLabels:
    """`sessions` là mọi phiên từ đầu lịch sử đến `cutoff`; `codes` theo khung, cùng độ dài."""

    sessions: list[date]
    codes: dict[str, np.ndarray]


def symbol_label_codes(
    history: pd.DataFrame,
    actions: Collection[CorporateAction],
    *,
    symbol: str,
    cutoff: date,
    history_start: date,
    labels: LabelsConfig,
    indicators: IndicatorProvider,
    calendar: TradingCalendar,
) -> SymbolLabels:
    """Dựng chuỗi giá điều chỉnh, ATR, nhãn từng khung và mã nhãn theo phiên.

    `history` là giá gốc của mã từ `history_start`.
    """
    adjusted = adjust_series(history, actions, as_of=cutoff)
    atr = indicators.compute(symbol, "atr", adjusted, n=ATR_SESSIONS)["atr"]
    sessions = calendar.trading_days(
        max(history_start, calendar.valid_from), min(cutoff, calendar.valid_through)
    )
    adjusted_days = list(adjusted["date"].dt.date)
    codes = {
        horizon: label_codes(
            make_labels(adjusted, horizon, labels=labels, calendar=calendar, atr14=atr),
            adjusted_days,
            sessions,
        )
        for horizon in labels.horizons
    }
    return SymbolLabels(sessions, codes)
