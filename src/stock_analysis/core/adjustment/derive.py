"""Quy đổi ngược phiên chỉ thiếu ở file giá gốc (F3.03 bước 4, research.md R7).

Giá gốc = giá điều chỉnh / hệ số tích lũy. Luôn dùng file điều chỉnh **sớm nhất** có phiên đó,
với sự kiện đến ngày cuối của chính file đó, nên sự kiện xảy ra về sau không làm đổi giá đã
quy đổi. Khối lượng lấy nguyên từ file, vì CafeF không điều chỉnh khối lượng.
"""

from collections.abc import Callable, Collection
from dataclasses import dataclass
from datetime import date

import numpy as np
import pandas as pd

from stock_analysis.core.adjustment.factors import PreviousSession, cumulative, day_factors
from stock_analysis.core.bars import PRICE_COLUMNS
from stock_analysis.core.models import CorporateAction


@dataclass(frozen=True)
class AdjustedFile:
    """Một file giá điều chỉnh. `load` trả giá của một mã, chỉ được gọi khi cần đến."""

    end: date
    load: Callable[[], pd.DataFrame]


def derive_missing(
    raw: pd.DataFrame,
    files: Collection[AdjustedFile],
    actions: Collection[CorporateAction],
    sessions: Collection[date],
) -> pd.DataFrame:
    """Giá gốc quy đổi cho các phiên trong `sessions` mà `raw` không có.

    `raw` là giá gốc thật của một mã. Phiên không có trong file điều chỉnh nào thì để trống.
    File cùng ngày cuối được xét theo thứ tự truyền vào.
    """
    pending = set(sessions) - set(raw["date"].dt.date)
    pieces = [raw.iloc[0:0]]
    for file in sorted(files, key=lambda f: f.end):
        if not pending:
            break
        if file.end < min(pending):
            continue
        adjusted = file.load()
        adjusted = adjusted[adjusted["date"] <= pd.Timestamp(file.end)].sort_values("date")
        found = adjusted[adjusted["date"].dt.date.isin(pending)]
        if found.empty:
            continue
        factors = day_factors(
            [a for a in actions if a.ex_date <= file.end], _previous_close(raw, adjusted)
        )
        price, _ = cumulative(factors, found["date"].to_numpy(dtype="datetime64[D]"))
        prices = {name: (found[name] / price).round(6) for name in PRICE_COLUMNS}
        pieces.append(found.assign(**prices, derived=True))
        pending -= set(found["date"].dt.date)

    if len(pieces) == 1:
        return pieces[0]
    return pd.concat(pieces[1:]).sort_values("date").reset_index(drop=True)


def _previous_close(
    raw: pd.DataFrame, adjusted: pd.DataFrame
) -> Callable[[date], PreviousSession | None]:
    """Giá gốc của phiên liền trước; phiên đó chỉ có giá điều chỉnh thì đánh dấu."""
    sides = []
    for bars in (raw.sort_values("date"), adjusted):
        sides.append(
            (bars["date"].to_numpy(dtype="datetime64[D]"), bars["close"].to_numpy(dtype="float64"))
        )

    def lookup(ex_date: date) -> PreviousSession | None:
        (raw_days, raw_closes), (days, closes) = sides
        day = np.datetime64(ex_date)
        mine = int(np.searchsorted(raw_days, day)) - 1
        theirs = int(np.searchsorted(days, day)) - 1
        if theirs >= 0 and (mine < 0 or days[theirs] > raw_days[mine]):
            return PreviousSession(float(closes[theirs]), adjusted=True)
        return None if mine < 0 else PreviousSession(float(raw_closes[mine]))

    return lookup
