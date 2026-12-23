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


def outside(day: date = DAY, symbol: str = "VNM", **fields: Any) -> CorporateAction:
    """Sự kiện do nguồn ngoài khai báo (không phải nhập tay, không phải suy ra)."""
    values = {"type": "cash_dividend", "amount": 1200, **fields}
    return CorporateAction.model_validate(
        {"symbol": symbol, "ex_date": day, "source": "vendor_x", **values}
    )


def merged(
    entries: Sequence[CorporateAction] = (),
    found: Sequence[CorporateAction] = (),
    rejected: Sequence[RejectedEntry] = (),
    external: Sequence[CorporateAction] | None = None,
) -> MergedActions:
    batch = ActionBatch(actions=tuple(entries), rejected=tuple(rejected))
    other = None if external is None else ActionBatch(actions=tuple(external))
    return merge_actions(batch, found, external=other, calendar=CALENDAR, window_sessions=5)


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


def test_without_an_external_source_the_result_is_as_before() -> None:
    entries, found = [manual()], [inferred(), inferred(symbol="MBB")]

    assert merged(entries, found, external=None) == merged(entries, found)
    assert merged(entries, found, external=None).conflicts == ()
    assert merged(entries, found, external=[]).actions == merged(entries, found).actions


def test_manual_wins_over_the_external_source_and_both_values_are_reported() -> None:
    result = merged([manual(amount=1000)], external=[outside(amount=1200)])

    (action,) = result.actions
    assert (action.source, action.amount) == ("manual", 1000)
    (conflict,) = result.conflicts
    assert "VNM" in conflict
    assert "2024-06-10" in conflict
    assert "1000" in conflict
    assert "1200" in conflict
    assert "vendor_x" in conflict


def test_the_same_figures_from_both_sources_are_not_a_conflict() -> None:
    result = merged([manual(amount=1200)], external=[outside(amount=1200)])

    assert [a.source for a in result.actions] == ["manual"]
    assert result.conflicts == ()


def test_the_conflict_is_decided_per_event_not_per_day() -> None:
    # Nhập tay: hai cổ tức cùng ngày. Nguồn ngoài chỉ có bản thứ nhất, lệch số liệu.
    result = merged(
        [manual(amount=1500), manual(amount=950, seq=2)],
        external=[outside(amount=1400), outside(amount=950, seq=2)],
    )

    assert [(a.source, a.amount, a.seq) for a in result.actions] == [
        ("manual", 1500, 1),
        ("manual", 950, 2),
    ]
    assert len(result.conflicts) == 1
    assert "1400" in result.conflicts[0]


def test_an_external_event_replaces_the_inferred_one_of_that_day() -> None:
    result = merged(found=[inferred(), inferred(symbol="MBB")], external=[outside()])

    assert kinds(result) == [("MBB", DAY, "inferred"), ("VNM", DAY, "cash_dividend")]
    assert [a.source for a in result.actions if a.symbol == "VNM"] == ["vendor_x"]
    assert result.conflicts == ()


def test_an_external_event_on_another_day_leaves_the_inferred_one() -> None:
    other_day = date(2024, 6, 12)

    result = merged(found=[inferred(other_day)], external=[outside()])

    assert kinds(result) == [("VNM", DAY, "cash_dividend"), ("VNM", other_day, "inferred")]


def test_an_external_event_confirms_a_manual_entry_for_the_nearby_window() -> None:
    # Nhập tay đúng ngày nguồn ngoài khai báo thì không bị coi là nhập lệch ngày,
    # nên sự kiện suy ra ở ngày khác trong cửa sổ không bị bỏ.
    result = merged(
        [manual(amount=1200)],
        [inferred(date(2024, 6, 12))],
        external=[outside(amount=1200)],
    )

    assert [(a.ex_date, a.type) for a in result.actions] == [
        (DAY, "cash_dividend"),
        (date(2024, 6, 12), "inferred"),
    ]
    assert result.warnings == ()


def test_an_external_event_outside_the_calendar_is_dropped_with_a_warning() -> None:
    result = merged(external=[outside(date(2024, 6, 8))])  # thứ Bảy

    assert result.actions == ()
    (warning,) = result.warnings
    assert "2024-06-08" in warning
    assert "không phải ngày giao dịch" in warning
