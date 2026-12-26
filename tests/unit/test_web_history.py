"""Trang lịch sử: dự báo cạnh kết quả thực (spec 003, US5, tiêu chí 1)."""

from collections.abc import Iterator
from datetime import date, timedelta
from pathlib import Path

import pytest

from stock_analysis.adapters.storage.sqlite.repository import SqliteRepository
from stock_analysis.core.models import OutcomeBatch
from stock_analysis.reporting.disclaimer import ENGLISH, VIETNAMESE
from stock_analysis.web.history import history_payload, history_view
from stock_analysis.web.views import NotFoundError
from tests.helpers.challenger_world import CALENDAR, fill, outcomes, sessions
from tests.helpers.report_world import (
    SESSION,
    config,
    forecast,
    open_repository,
    store,
    symbols,
)


@pytest.fixture
def repository(tmp_path: Path) -> Iterator[SqliteRepository]:
    found = open_repository(tmp_path)
    yield found
    found.close()


def test_the_symbol_and_the_dates_limit_the_rows(repository: SqliteRepository) -> None:
    fill(repository, with_challenger=True)
    start, end = date(2024, 5, 6), date(2024, 5, 17)

    view = history_view(repository=repository, config=config(), symbol="MBB", start=start, end=end)

    days = [day for day in sessions() if start <= day <= end]
    # Hai khung mỗi phiên; challenger cùng ngày không được lẫn vào.
    assert view.total == len(days) * 2
    assert {row.symbol for row in view.rows} == {"MBB"}
    assert {row.as_of_date for row in view.points} == set(days)
    assert [row.as_of_date for row in view.rows] == sorted(
        (row.as_of_date for row in view.rows), reverse=True
    )


def test_a_matured_forecast_has_its_real_result_and_the_others_say_pending(
    repository: SqliteRepository,
) -> None:
    fill(repository, with_challenger=False)

    view = history_view(repository=repository, config=config(), symbol="MBB")

    for row in view.points:
        ahead = 5 if row.horizon == "h5" else 20
        if CALENDAR.add_sessions(row.as_of_date, ahead) <= SESSION:
            assert (row.status, row.actual) == ("ok", "SIDEWAYS")
            assert row.hit is (row.label == "SIDEWAYS")
        else:
            assert (row.status, row.actual, row.hit) == ("pending", None, None)
    assert {row.status for row in view.points} == {"ok", "pending"}


def test_a_suspect_result_is_named_and_is_neither_right_nor_wrong(
    repository: SqliteRepository,
) -> None:
    item = forecast("MBB", date(2024, 5, 6), "h5", "SIDEWAYS")
    store(repository, [item])
    batches: list[OutcomeBatch] = outcomes([item], suspect=True)
    repository.save_outcomes(batches)

    [row] = history_view(repository=repository, config=config(), symbol="MBB").rows

    assert (row.status, row.hit) == ("suspect", None)


def test_without_dates_the_last_three_months_are_shown(repository: SqliteRepository) -> None:
    old = SESSION - timedelta(days=200)
    store(repository, [forecast("MBB", day, "h5", "UP") for day in (old, SESSION)])

    view = history_view(repository=repository, config=config(), symbol="MBB")

    assert (view.end, view.start) == (SESSION, SESSION - timedelta(days=90))
    assert [row.as_of_date for row in view.rows] == [SESSION]


def test_rows_are_paged_but_the_figure_has_them_all(repository: SqliteRepository) -> None:
    fill(repository, with_challenger=False)
    base = config()
    dashboard = base.delivery.dashboard.model_copy(update={"page_size": 7})
    small = base.model_copy(
        update={"delivery": base.delivery.model_copy(update={"dashboard": dashboard})}
    )

    first = history_view(repository=repository, config=small, symbol="MBB")
    second = history_view(repository=repository, config=small, symbol="MBB", page=2)

    assert len(first.rows) == len(second.rows) == 7
    assert first.pages == -(-first.total // 7)
    assert not {r.forecast_id for r in first.rows} & {r.forecast_id for r in second.rows}
    assert len(first.points) == first.total == len(sessions()) * 2


def test_an_empty_store_and_an_unknown_symbol(repository: SqliteRepository) -> None:
    view = history_view(repository=repository, config=config())

    assert (view.start, view.end, view.total, view.rows) == (None, None, 0, ())
    assert view.symbols == tuple(symbols())
    with pytest.raises(NotFoundError):
        history_view(repository=repository, config=config(), symbol="AAPL")


def test_the_payload_has_the_rows_and_the_disclaimer(repository: SqliteRepository) -> None:
    fill(repository, with_challenger=False)
    view = history_view(repository=repository, config=config(), symbol="MBB")

    payload = history_payload(view, "en")

    assert payload["disclaimer"] == {"vi": VIETNAMESE, "en": ENGLISH}
    assert payload["total"] == view.total
    assert len(payload["items"]) == len(view.rows)
    assert {"label", "actual", "status", "hit"} <= set(payload["items"][0])
