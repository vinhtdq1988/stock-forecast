"""Điều chỉnh chuỗi giá của một mã đến ngày `as_of` (F3.03 bước 2–3)."""

from collections.abc import Collection
from datetime import date

import numpy as np
import pandas as pd

from stock_analysis.core.adjustment.factors import PreviousSession, cumulative, day_factors
from stock_analysis.core.bars import PRICE_COLUMNS
from stock_analysis.core.models import CorporateAction


def adjust_series(
    bars: pd.DataFrame, actions: Collection[CorporateAction], *, as_of: date
) -> pd.DataFrame:
    """Giá các phiên ≤ `as_of`, điều chỉnh bằng sự kiện có `ex_date` ≤ `as_of`.

    `bars` là giá gốc của một mã. Kết quả là bảng mới có thêm `adj_factor` và `vol_factor`;
    khối lượng được làm tròn về số nguyên.
    """
    frame = bars[bars["date"] <= pd.Timestamp(as_of)].sort_values("date").reset_index(drop=True)
    days = frame["date"].to_numpy(dtype="datetime64[D]")
    closes = frame["close"].to_numpy(dtype="float64")

    def previous_close(ex_date: date) -> PreviousSession | None:
        position = int(np.searchsorted(days, np.datetime64(ex_date))) - 1
        return None if position < 0 else PreviousSession(float(closes[position]))

    factors = day_factors([a for a in actions if a.ex_date <= as_of], previous_close)
    price, volume = cumulative(factors, days)
    for column in PRICE_COLUMNS:
        frame[column] = frame[column] * price
    frame["volume"] = np.rint(frame["volume"].to_numpy() * volume).astype("int64")
    return frame.assign(adj_factor=price, vol_factor=volume)
