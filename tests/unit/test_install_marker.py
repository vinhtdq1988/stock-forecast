"""`record_first_install`: dòng `schedule_install` là mốc bắt đầu đếm phiên bị lỡ."""

import uuid
from collections.abc import Iterator
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from stock_analysis.adapters.storage.sqlite.repository import SqliteRepository
from stock_analysis.pipeline.health import INSTALL_STEP
from stock_analysis.pipeline.install_marker import record_first_install
from tests.helpers.clock import FakeClock

NOW = datetime.fromisoformat("2026-12-21T10:00:00+07:00")


@pytest.fixture
def repository(tmp_path: Path) -> Iterator[SqliteRepository]:
    found = SqliteRepository(tmp_path / "db.sqlite")
    found.migrate()
    yield found
    found.close()


def test_the_first_call_writes_exactly_one_row(repository: SqliteRepository) -> None:
    clock = FakeClock(NOW)
    run_id = str(uuid.uuid4())

    written = record_first_install(repository, clock, run_id=run_id, message="cài lần đầu")

    [row] = repository.list_runs(step=INSTALL_STEP)
    assert written is True
    assert (row.symbol, row.status, row.run_id) == ("*", "ok", run_id)
    assert row.message == "cài lần đầu"
    assert row.started_at == clock.now()


def test_a_second_call_writes_nothing_more(repository: SqliteRepository) -> None:
    clock = FakeClock(NOW)
    first = str(uuid.uuid4())
    record_first_install(repository, clock, run_id=first, message="lần một")
    clock.advance(timedelta(days=1))

    written = record_first_install(repository, clock, run_id=str(uuid.uuid4()), message="lần hai")

    [row] = repository.list_runs(step=INSTALL_STEP)
    assert written is False
    assert row.run_id == first
