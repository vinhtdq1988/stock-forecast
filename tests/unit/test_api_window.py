"""`api_window`: chỉ gọi mạng cho phiên chưa có, phiên chưa đóng và vài phiên gần nhất (FR-020)."""

from datetime import date

import pytest

from stock_analysis.adapters.datasource.api_window import api_window, as_ranges

# Mười phiên liên tiếp: 03–07/06/2024 rồi 10–14/06/2024 (D[0]..D[9]).
D = [date(2024, 6, day) for day in (3, 4, 5, 6, 7, 10, 11, 12, 13, 14)]


def test_a_settled_old_session_is_not_called_again() -> None:
    assert api_window(D[:5], stored=D, closed=D, refetch_sessions=3) == []
    assert api_window(D[:5], stored=D[:5], closed=D, refetch_sessions=3) == []


def test_the_latest_sessions_are_always_called_again_even_when_stored() -> None:
    assert api_window(D, stored=D, closed=D, refetch_sessions=3) == D[7:]


def test_a_session_missing_from_the_store_is_called() -> None:
    stored = [d for d in D if d != D[3]]

    assert api_window(D, stored=stored, closed=D, refetch_sessions=2) == [D[3], D[8], D[9]]


def test_a_session_not_yet_closed_is_called_even_when_stored() -> None:
    # Phiên cuối chưa đóng: có file nhưng chưa chắc đủ.
    closed = D[:9]

    assert api_window(D, stored=D, closed=closed, refetch_sessions=3) == [D[6], D[7], D[8], D[9]]


def test_an_empty_store_calls_every_wanted_session() -> None:
    assert api_window(D[:4], stored=[], closed=D, refetch_sessions=2) == D[:4]


def test_the_same_old_range_asked_twice_has_no_request_the_second_time() -> None:
    old = D[:5]
    first = api_window(old, stored=[], closed=D, refetch_sessions=3)
    second = api_window(old, stored=[*first], closed=D, refetch_sessions=3)

    assert first == old
    assert second == []


def test_refetching_one_session_calls_only_the_last_one() -> None:
    assert api_window(D, stored=D, closed=D, refetch_sessions=1) == [D[9]]


def test_nothing_wanted_means_nothing_to_call() -> None:
    assert api_window([], stored=D, closed=D, refetch_sessions=3) == []


def test_refetch_sessions_must_be_at_least_one() -> None:
    with pytest.raises(ValueError, match="refetch_sessions"):
        api_window(D, stored=D, closed=D, refetch_sessions=0)


def test_the_result_is_sorted_and_without_duplicates() -> None:
    assert api_window([D[2], D[0], D[2]], stored=[], closed=D, refetch_sessions=1) == [D[0], D[2]]


def test_consecutive_sessions_become_one_range_across_a_weekend() -> None:
    days = [D[0], D[1], D[4], D[5], D[7]]

    assert as_ranges(days, sessions=D) == [(D[0], D[1]), (D[4], D[5]), (D[7], D[7])]


def test_a_gap_of_one_unwanted_session_splits_the_range() -> None:
    assert as_ranges([D[0], D[2]], sessions=D) == [(D[0], D[0]), (D[2], D[2])]


def test_no_days_give_no_ranges() -> None:
    assert as_ranges([], sessions=D) == []
