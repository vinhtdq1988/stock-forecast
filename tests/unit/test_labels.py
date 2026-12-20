"""Nhãn xu thế (F6.01)."""

import math
from datetime import date
from typing import Any

import pandas as pd

from stock_analysis.config.schema import LabelsConfig
from stock_analysis.core.adjustment.series import adjust_series
from stock_analysis.core.calendar import TradingCalendar
from stock_analysis.core.labels import LABELS_VERSION, make_labels
from stock_analysis.core.models import CorporateAction

CALENDAR = TradingCalendar([], valid_from=date(2024, 1, 1), valid_through=date(2024, 12, 31))
DAYS = pd.bdate_range("2024-06-03", periods=8)


def config(**changes: Any) -> LabelsConfig:
    values = {
        "horizons": {"h2": 2},
        "method": "atr",
        "k": 0.5,
        "fixed_pct": {"h2": 0.03},
        **changes,
    }
    return LabelsConfig.model_validate(values)


def bars(closes: list[float]) -> pd.DataFrame:
    return pd.DataFrame({"date": DAYS[: len(closes)], "close": closes})


def labels(table: pd.DataFrame, atr: float = 2.0, **changes: Any) -> list[str | None]:
    series = pd.Series(atr, index=table.index)
    result = make_labels(table, "h2", labels=config(**changes), calendar=CALENDAR, atr14=series)
    return result.tolist()


def test_atr_threshold_matches_the_hand_calculation() -> None:
    # thr = 0,5 × 2 / 100 × √2 ≈ 0,014142
    threshold = 0.5 * 2 / 100 * math.sqrt(2)
    assert 0.014 < threshold < 0.015

    assert labels(bars([100.0, 100.0, 101.5]))[0] == "UP"
    assert labels(bars([100.0, 100.0, 101.4]))[0] == "SIDEWAYS"
    assert labels(bars([100.0, 100.0, 98.6]))[0] == "SIDEWAYS"
    assert labels(bars([100.0, 100.0, 98.5]))[0] == "DOWN"


def test_fixed_threshold_ignores_atr() -> None:
    closes = [100.0, 100.0, 103.1, 97.1]

    assert labels(bars(closes), atr=50.0, method="fixed")[:2] == ["UP", "SIDEWAYS"]


def test_the_last_sessions_and_missing_atr_have_no_label() -> None:
    table = bars([100.0, 100.0, 100.0, 100.0])
    atr = pd.Series([math.nan, 2.0, 2.0, 2.0], index=table.index)

    result = make_labels(table, "h2", labels=config(), calendar=CALENDAR, atr14=atr)

    assert result.tolist() == [None, "SIDEWAYS", None, None]
    assert result.index.equals(table.index)


def test_a_missing_target_session_gives_no_label() -> None:
    # Bỏ phiên thứ ba: ngày đầu có đích là phiên đó, các ngày khác giữ đúng phiên đích.
    full = bars([100.0, 100.0, 500.0, 100.0, 110.0, 110.0])
    table = full.drop(index=2)

    assert labels(table) == [None, "SIDEWAYS", "UP", None, None]


def test_sessions_are_counted_by_the_calendar_not_by_rows() -> None:
    # Phiên thứ hai bị thiếu; đích của ngày đầu vẫn là phiên thứ ba.
    table = bars([100.0, 100.0, 110.0, 90.0]).drop(index=1)

    assert labels(table)[0] == "UP"


def test_an_ex_dividend_day_does_not_create_a_false_down_label() -> None:
    table = bars([100.0, 100.0, 80.0, 80.0]).assign(
        symbol="VNM", open=1.0, high=1.0, low=1.0, volume=1
    )
    event = CorporateAction(
        symbol="VNM",
        ex_date=DAYS[2].date(),
        type="inferred",
        factor=0.8,
        source="csv_cafef",
    )
    adjusted = adjust_series(table, [event], as_of=DAYS[3].date())

    assert labels(table)[0] == "DOWN"
    assert labels(adjusted)[0] == "SIDEWAYS"


def test_labelling_declares_its_version() -> None:
    assert LABELS_VERSION.startswith("labels@")
