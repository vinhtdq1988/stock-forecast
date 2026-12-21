"""`classify_return`: quy tắc so lợi suất với ngưỡng, dùng chung cho nhãn backtest và chấm điểm."""

from datetime import date

import pandas as pd
import pytest

from stock_analysis.config.schema import LabelsConfig
from stock_analysis.core.calendar import TradingCalendar
from stock_analysis.core.labels import classify_return, make_labels

CALENDAR = TradingCalendar([], valid_from=date(2024, 1, 1), valid_through=date(2024, 12, 31))
DAYS = pd.bdate_range("2024-06-03", periods=3)


@pytest.mark.parametrize(
    ("change", "expected"),
    [
        (0.0, "SIDEWAYS"),
        (0.02, "SIDEWAYS"),
        (-0.02, "SIDEWAYS"),
        (0.0200001, "UP"),
        (-0.0200001, "DOWN"),
        (0.5, "UP"),
        (-0.5, "DOWN"),
    ],
)
def test_a_change_exactly_at_the_threshold_is_sideways(change: float, expected: str) -> None:
    assert classify_return(change, 0.02) == expected


def test_make_labels_gives_the_same_label_as_classify_return() -> None:
    # Giá 100 → 101 sau hai phiên: lợi suất 0,01, ngưỡng cố định 0,01 thì đúng biên.
    config = LabelsConfig.model_validate(
        {"horizons": {"h2": 2}, "method": "fixed", "k": 0.5, "fixed_pct": {"h2": 0.01}}
    )
    for last in (101.0, 101.5, 98.5):
        table = pd.DataFrame({"date": DAYS, "close": [100.0, 100.0, last]})
        atr = pd.Series(1.0, index=table.index)

        found = make_labels(table, "h2", labels=config, calendar=CALENDAR, atr14=atr).iloc[0]

        assert found == classify_return(last / 100.0 - 1, 0.01)
