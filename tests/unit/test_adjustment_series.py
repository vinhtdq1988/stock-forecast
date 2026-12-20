"""Điều chỉnh chuỗi giá đến một ngày (F3.03 bước 2–3)."""

from datetime import date
from typing import Any

import pandas as pd
import pytest

from stock_analysis.core.adjustment.series import adjust_series
from stock_analysis.core.models import CorporateAction

DAYS = [date(2024, 6, day) for day in (3, 4, 5, 6, 7)]


def bars(closes: tuple[float, ...] = (100.0, 100.0, 80.0, 80.0, 80.0)) -> pd.DataFrame:
    values = list(closes)
    return pd.DataFrame(
        {
            "symbol": "VNM",
            "date": pd.to_datetime(DAYS),
            "open": values,
            "high": [value + 1 for value in values],
            "low": [value - 1 for value in values],
            "close": values,
            "volume": [1000, 1001, 1002, 1003, 1004],
            "derived": False,
        }
    )


def action(type_: str, day: date, **fields: Any) -> CorporateAction:
    source = "csv_cafef" if type_ == "inferred" else "manual"
    values = {"symbol": "VNM", "ex_date": day, "type": type_, "source": source, **fields}
    return CorporateAction.model_validate(values)


def test_a_cash_dividend_lowers_earlier_prices_and_keeps_volume() -> None:
    events = [action("cash_dividend", DAYS[2], amount=20)]

    result = adjust_series(bars(), events, as_of=DAYS[-1])

    assert result["close"].tolist() == pytest.approx([80.0, 80.0, 80.0, 80.0, 80.0])
    assert result["high"].tolist()[:2] == pytest.approx([80.8, 80.8])
    assert result["adj_factor"].tolist() == pytest.approx([0.8, 0.8, 1.0, 1.0, 1.0])
    assert result["vol_factor"].tolist() == [1.0] * 5
    assert result["volume"].tolist() == [1000, 1001, 1002, 1003, 1004]


def test_an_inferred_event_keeps_volume_too() -> None:
    result = adjust_series(bars(), [action("inferred", DAYS[2], factor=0.8)], as_of=DAYS[-1])

    assert result["close"].tolist()[:2] == pytest.approx([80.0, 80.0])
    assert result["volume"].tolist() == [1000, 1001, 1002, 1003, 1004]


def test_a_20_percent_stock_dividend_scales_earlier_volume_by_1_2() -> None:
    result = adjust_series(bars(), [action("stock_dividend", DAYS[2], ratio=0.2)], as_of=DAYS[-1])

    assert result["volume"].tolist() == [1200, 1201, 1002, 1003, 1004]
    assert result["volume"].dtype == "int64"
    assert result["vol_factor"].tolist() == pytest.approx([1.2, 1.2, 1.0, 1.0, 1.0])


def test_only_events_up_to_as_of_are_used_and_later_bars_are_cut() -> None:
    events = [
        action("inferred", DAYS[2], factor=0.8),
        action("inferred", DAYS[4], factor=0.5),
    ]

    result = adjust_series(bars(), events, as_of=DAYS[3])

    assert result["date"].dt.date.tolist() == DAYS[:4]
    assert result["close"].tolist() == pytest.approx([80.0, 80.0, 80.0, 80.0])


def test_the_input_is_not_changed_and_extra_columns_survive() -> None:
    original = bars().assign(file_id="x")

    result = adjust_series(original, [action("inferred", DAYS[2], factor=0.8)], as_of=DAYS[-1])

    assert original["close"].tolist()[0] == 100.0
    assert result["file_id"].tolist() == ["x"] * 5
    assert "adj_factor" not in original.columns


def test_no_events_and_events_before_the_data_change_nothing() -> None:
    early = [action("cash_dividend", date(2024, 1, 2), amount=5)]

    for events in ([], early):
        result = adjust_series(bars(), events, as_of=DAYS[-1])
        assert result["close"].tolist() == bars()["close"].tolist()
        assert result["adj_factor"].tolist() == [1.0] * 5
    assert adjust_series(bars().iloc[0:0], early, as_of=DAYS[-1]).empty
