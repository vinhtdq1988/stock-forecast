"""So giá tự điều chỉnh với giá điều chỉnh của CafeF (F3.03 bước 6)."""

from datetime import date
from typing import Any

import pandas as pd
import pytest

from stock_analysis.core.adjustment.compare import compare_adjusted
from stock_analysis.core.adjustment.series import adjust_series
from stock_analysis.core.models import AdjustmentMismatch, CorporateAction

DAYS = [day.date() for day in pd.bdate_range("2024-06-03", "2024-06-21")]
# Cổ tức cổ phiếu 25% ngày 12/06: hệ số đúng là 0,8.
EX = date(2024, 6, 12)


def raw_bars(derived: tuple[date, ...] = ()) -> pd.DataFrame:
    closes = [100.0 if day < EX else 80.0 for day in DAYS]
    return pd.DataFrame(
        {
            "symbol": "VNM",
            "date": pd.to_datetime(DAYS),
            **dict.fromkeys(("open", "high", "low", "close"), closes),
            "volume": 100,
            "derived": [day in derived for day in DAYS],
        }
    )


def source_bars(factor: float = 0.8) -> pd.DataFrame:
    frame = raw_bars()
    frame.loc[frame["date"] < pd.Timestamp(EX), "close"] *= factor
    return frame[["date", "close"]]


def action(type_: str, day: date = EX, **fields: Any) -> CorporateAction:
    source = "csv_cafef" if type_ == "inferred" else "manual"
    values = {"symbol": "VNM", "ex_date": day, "type": type_, "source": source, **fields}
    return CorporateAction.model_validate(values)


def compare(
    events: list[CorporateAction],
    source: pd.DataFrame | None = None,
    raw: pd.DataFrame | None = None,
) -> list[AdjustmentMismatch]:
    own = adjust_series(raw_bars() if raw is None else raw, events, as_of=DAYS[-1])
    return compare_adjusted(
        own,
        source_bars() if source is None else source,
        events,
        mismatch_threshold=0.005,
        change_tolerance=0.002,
    )


def test_a_correct_manual_event_leaves_nothing_to_report() -> None:
    assert compare([action("stock_dividend", ratio=0.25)]) == []


def test_a_wrong_ratio_is_reported_once_on_the_right_day() -> None:
    (found,) = compare([action("stock_dividend", ratio=0.20)])

    assert (found.kind, found.change_date) == ("price_mismatch", EX)
    assert found.affected_sessions == sum(1 for day in DAYS if day < EX)
    assert found.own_factor == pytest.approx(1 / 1.2)
    assert found.source_factor == pytest.approx(0.8)
    assert found.explanation is None


def test_a_missing_event_is_reported_on_the_day_the_ratio_changes() -> None:
    (found,) = compare([])

    assert (found.kind, found.change_date, found.own_factor) == ("price_mismatch", EX, 1.0)


def test_two_wrong_days_make_two_groups() -> None:
    other = date(2024, 6, 6)

    found = compare([action("cash_dividend", other, amount=10)])

    assert [(m.change_date, m.affected_sessions) for m in found] == [
        (other, 3),
        (EX, sum(1 for day in DAYS if other <= day < EX)),
    ]


def test_differences_within_the_threshold_are_not_reported() -> None:
    assert compare([action("stock_dividend", ratio=0.25)], source_bars(0.8 * 1.004)) == []


def test_missing_days_are_kept_apart_from_price_differences() -> None:
    source = source_bars()
    gone_from_source, gone_from_own = DAYS[3], DAYS[10]
    source = source[source["date"] != pd.Timestamp(gone_from_source)]
    raw = raw_bars()
    raw = raw[raw["date"] != pd.Timestamp(gone_from_own)]

    found = compare([action("stock_dividend", ratio=0.25)], source, raw)

    assert [(m.kind, m.change_date, m.affected_sessions) for m in found] == [
        ("missing_day", gone_from_source, 1),
        ("missing_day", gone_from_own, 1),
    ]


def test_derived_sessions_are_not_compared() -> None:
    derived = (DAYS[0], DAYS[1])
    source = source_bars()
    source.loc[source["date"].dt.date.isin(derived), "close"] = 1.0

    assert compare([action("stock_dividend", ratio=0.25)], source, raw_bars(derived)) == []


def test_inferred_days_are_listed_as_unverified() -> None:
    (found,) = compare([action("inferred", factor=0.8)])

    assert (found.kind, found.change_date) == ("inferred", EX)
    assert found.own_factor == found.source_factor == 0.8
    assert found.affected_sessions == sum(1 for day in DAYS if day < EX)
    assert found.explanation is not None
    assert "chưa xác minh" in found.explanation


def test_nothing_to_compare_with_gives_no_price_findings() -> None:
    assert compare([], source_bars().iloc[0:0]) == []
