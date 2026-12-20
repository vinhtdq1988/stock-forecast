"""Hợp nhất sự kiện nhập tay và sự kiện suy ra (research.md R6, `data-model.md`)."""

from collections.abc import Sequence
from datetime import date
from typing import Any

from stock_analysis.core.adjustment.merge import MergedActions, merge_actions
from stock_analysis.core.calendar import TradingCalendar
from stock_analysis.core.models import ActionBatch, CorporateAction, RejectedEntry

CALENDAR = TradingCalendar([], valid_from=date(2024, 1, 1), valid_through=date(2024, 12, 31))
# Thứ Hai 10/06/2024 và các phiên quanh đó.
DAY = date(2024, 6, 10)


def manual(day: date = DAY, symbol: str = "VNM", **fields: Any) -> CorporateAction:
    values = {"type": "cash_dividend", "amount": 1000, **fields}
    return CorporateAction.model_validate(
        {"symbol": symbol, "ex_date": day, "source": "manual", **values}
    )


def inferred(day: date = DAY, symbol: str = "VNM") -> CorporateAction:
    return CorporateAction(
        symbol=symbol, ex_date=day, type="inferred", factor=0.97, source="csv_cafef"
    )


def merged(
    entries: Sequence[CorporateAction] = (),
    found: Sequence[CorporateAction] = (),
    rejected: Sequence[RejectedEntry] = (),
) -> MergedActions:
    batch = ActionBatch(actions=tuple(entries), rejected=tuple(rejected))
    return merge_actions(batch, found, calendar=CALENDAR, window_sessions=5)


def kinds(result: MergedActions) -> list[tuple[str, date, str]]:
    return [(a.symbol, a.ex_date, a.type) for a in result.actions]


def test_without_manual_entries_every_event_is_inferred() -> None:
    result = merged(found=[inferred(), inferred(symbol="MBB")])

    assert kinds(result) == [("MBB", DAY, "inferred"), ("VNM", DAY, "inferred")]
    assert result.warnings == ()


def test_a_manual_entry_replaces_the_inferred_one_of_that_day() -> None:
    result = merged([manual()], [inferred(), inferred(symbol="MBB")])

    assert kinds(result) == [("MBB", DAY, "inferred"), ("VNM", DAY, "cash_dividend")]
    assert result.warnings == ()


def test_two_dividends_on_one_day_stay_two_events() -> None:
    result = merged([manual(amount=1500), manual(amount=950, seq=2)], [inferred()])

    assert [(a.amount, a.seq) for a in result.actions] == [(1500, 1), (950, 2)]


def test_one_broken_entry_drops_every_manual_entry_of_that_day() -> None:
    broken = RejectedEntry(symbol="VNM", ex_date=DAY, reason="thiếu ratio")

    result = merged([manual()], [inferred()], [broken])

    assert kinds(result) == [("VNM", DAY, "inferred")]
    (warning,) = result.warnings
    assert "VNM" in warning
    assert "2024-06-10" in warning
    assert "thiếu ratio" in warning


def test_a_broken_entry_without_a_day_is_only_warned_about() -> None:
    broken = RejectedEntry(symbol="VNM", ex_date=None, reason="ngày sai")

    result = merged([manual()], rejected=[broken])

    assert kinds(result) == [("VNM", DAY, "cash_dividend")]
    assert len(result.warnings) == 1


def test_an_entry_one_session_off_is_not_applied_twice() -> None:
    # Nhập thứ Sáu 07/06 trong khi CafeF đổi ngày thứ Hai 10/06.
    result = merged([manual(date(2024, 6, 7))], [inferred()])

    assert kinds(result) == [("VNM", date(2024, 6, 7), "cash_dividend")]
    (warning,) = result.warnings
    assert "2024-06-07" in warning
    assert "2024-06-10" in warning


def test_the_window_counts_sessions_not_calendar_days() -> None:
    near = merged([manual(date(2024, 6, 3))], [inferred()])  # cách 5 phiên
    far = merged([manual(date(2024, 5, 31))], [inferred()])  # cách 6 phiên

    assert [a.type for a in near.actions] == ["cash_dividend"]
    assert [a.type for a in far.actions] == ["cash_dividend", "inferred"]
    assert far.warnings == ()


def test_an_entry_matching_a_change_does_not_hide_its_neighbours() -> None:
    result = merged([manual()], [inferred(), inferred(date(2024, 6, 12))])

    assert [a.ex_date for a in result.actions] == [DAY, date(2024, 6, 12)]


def test_an_ex_date_that_is_not_a_trading_day_is_warned_about() -> None:
    saturday, unknown = date(2024, 6, 8), date(2030, 1, 2)

    result = merged([manual(saturday), manual(unknown)], [inferred()])

    assert kinds(result) == [("VNM", DAY, "inferred")]
    assert len(result.warnings) == 2
    assert "không phải ngày giao dịch" in result.warnings[0]
