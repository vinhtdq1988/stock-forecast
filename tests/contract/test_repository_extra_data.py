"""Kho dữ liệu bổ sung: lưu, đọc lại, nạp lại không tạo dòng trùng (spec 003, US4)."""

from collections.abc import Iterator
from dataclasses import replace
from datetime import date, datetime
from pathlib import Path

import pytest

from stock_analysis.adapters.storage.sqlite.repository import SqliteRepository
from stock_analysis.core.extra_data import BreadthDay, ExtraBatch, ExtraData, FlowDay
from tests.helpers.clock import VIETNAM
from tests.helpers.extra_data import reports

AT = datetime(2024, 6, 28, 22, tzinfo=VIETNAM)
DAY, NEXT = date(2024, 6, 27), date(2024, 6, 28)
REPORTS = reports(2023, [10.0, 11.0])
BATCH = ExtraBatch(
    flows=(FlowDay("MBB", NEXT, foreign_net=5.0), FlowDay("MBB", DAY, -2.0, 3.0, 4.0)),
    breadth=(BreadthDay(DAY, 200, 100, 30),),
    reports=REPORTS,
)


@pytest.fixture
def repository(tmp_path: Path) -> Iterator[SqliteRepository]:
    found = SqliteRepository(tmp_path / "db.sqlite")
    found.migrate()
    yield found
    found.close()


def test_what_is_saved_is_read_back_in_day_order(repository: SqliteRepository) -> None:
    assert repository.save_extra_data(BATCH, source="x", at=AT) == 5

    assert repository.load_extra_data("MBB") == ExtraData(
        flows=(BATCH.flows[1], BATCH.flows[0]), breadth=BATCH.breadth, reports=REPORTS
    )


def test_loading_again_adds_nothing_and_keeps_the_first_values(
    repository: SqliteRepository,
) -> None:
    repository.save_extra_data(BATCH, source="x", at=AT)
    before = repository.load_extra_data("MBB")
    changed = replace(BATCH, flows=(FlowDay("MBB", DAY, foreign_net=99.0),))

    assert repository.save_extra_data(BATCH, source="x", at=AT) == 0
    assert repository.save_extra_data(changed, source="x", at=AT) == 0
    assert repository.load_extra_data("MBB") == before


def test_the_same_row_twice_in_one_batch_is_saved_once(repository: SqliteRepository) -> None:
    twice = ExtraBatch(breadth=BATCH.breadth * 2)

    assert repository.save_extra_data(twice, source="x", at=AT) == 1


def test_symbols_share_the_breadth_but_not_the_rest(repository: SqliteRepository) -> None:
    repository.save_extra_data(BATCH, source="x", at=AT)

    assert repository.load_extra_data("VNM") == ExtraData(breadth=BATCH.breadth)


def test_a_report_without_a_publication_date_saves_nothing(repository: SqliteRepository) -> None:
    bad = replace(BATCH, reports=(replace(REPORTS[0], report_date=None),))

    with pytest.raises(ValueError, match="ngày công bố"):
        repository.save_extra_data(bad, source="x", at=AT)

    assert repository.load_extra_data("MBB") == ExtraData()
