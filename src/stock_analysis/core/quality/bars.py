"""Quy tắc về từng dòng giá: bốn mức giá, giá trị âm, dòng trùng, thứ tự ngày (F3.02).

Vi phạm chỉ được báo, không sửa giá của nguồn.
"""

from collections.abc import Hashable

import pandas as pd

from stock_analysis.core.models import QualityIssue, QualityRule

_PRICES = ("open", "high", "low", "close")


def _issue(row: pd.Series, rule: QualityRule, value: str, message: str) -> QualityIssue:
    return QualityIssue(
        symbol=row["symbol"],
        date=row["date"].date(),
        rule=rule,
        severity="ERROR",
        value=value,
        message=message,
    )


def _prices_text(row: pd.Series) -> str:
    return "O={:g} H={:g} L={:g} C={:g}".format(*(row[name] for name in _PRICES))


def ohlc_order(bars: pd.DataFrame) -> list[QualityIssue]:
    """`low ≤ min(open, close)` và `max(open, close) ≤ high`."""
    ends = bars[["open", "close"]]
    bad = (bars["low"] > ends.min(axis=1)) | (ends.max(axis=1) > bars["high"])
    return [
        _issue(row, "Q_OHLC_ORDER", _prices_text(row), "Bốn mức giá mâu thuẫn nhau")
        for _, row in bars[bad].iterrows()
    ]


def non_negative(bars: pd.DataFrame) -> list[QualityIssue]:
    """Giá phải lớn hơn 0, khối lượng không âm."""
    bad = (bars[list(_PRICES)] <= 0).any(axis=1) | (bars["volume"] < 0)
    return [
        _issue(
            row,
            "Q_NON_NEGATIVE",
            f"{_prices_text(row)} V={row['volume']}",
            "Có giá không dương hoặc khối lượng âm",
        )
        for _, row in bars[bad].iterrows()
    ]


def duplicate_dates(bars: pd.DataFrame) -> list[QualityIssue]:
    """Nhiều dòng cùng `(symbol, date)`: báo một lần cho mỗi cặp."""
    repeated = bars[bars.duplicated(["symbol", "date"], keep=False)]
    counts: dict[Hashable, int] = dict(repeated.groupby(["symbol", "date"], sort=False).size())
    return [
        _issue(
            row,
            "Q_DUPLICATE",
            str(counts[row["symbol"], row["date"]]),
            f"Có {counts[row['symbol'], row['date']]} dòng cùng mã và ngày",
        )
        for _, row in repeated.drop_duplicates(["symbol", "date"]).iterrows()
    ]


def date_order(bars: pd.DataFrame) -> list[QualityIssue]:
    """Ngày của một mã phải tăng dần."""
    step = bars.groupby("symbol", sort=False)["date"].diff()
    return [
        _issue(row, "Q_ORDER", row["date"].date().isoformat(), "Ngày đứng sau một ngày muộn hơn")
        for _, row in bars[step < pd.Timedelta(0)].iterrows()
    ]


def check_bars(bars: pd.DataFrame) -> list[QualityIssue]:
    """Cả bốn quy tắc về dòng giá."""
    if bars.empty:
        return []
    return [
        *ohlc_order(bars),
        *non_negative(bars),
        *duplicate_dates(bars),
        *date_order(bars),
    ]
