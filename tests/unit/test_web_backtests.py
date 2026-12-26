"""Trang backtest: danh sách, chi tiết, và không đọc file ngoài thư mục kết quả (spec 003, US5)."""

import uuid
from collections.abc import Iterator
from pathlib import Path

import pytest

from stock_analysis.adapters.storage.sqlite.repository import SqliteRepository
from stock_analysis.web.backtests import backtest_view, backtests_view, read_report
from stock_analysis.web.views import NotFoundError
from tests.helpers.promotion_world import backtest_run, fill_ready
from tests.helpers.report_world import open_repository

CHAMPION, SPEC = "specCHAMPION", "specUNGVIEN1"


@pytest.fixture
def repository(tmp_path: Path) -> Iterator[SqliteRepository]:
    found = open_repository(tmp_path / "db")
    yield found
    found.close()


def test_the_newest_run_comes_first(repository: SqliteRepository) -> None:
    first, second = backtest_run(SPEC, CHAMPION), backtest_run(SPEC, CHAMPION)
    fill_ready(repository, champion=CHAMPION, spec=SPEC, run=first)
    repository.save_backtest_run(second)

    view = backtests_view(repository=repository, page=1, page_size=1)

    assert [item.run_id for item in view.items] == [second.run_id]
    assert (view.total, view.pages) == (2, 2)
    assert backtests_view(repository=repository, page=2, page_size=1).items == (first,)


def test_the_detail_has_the_run_the_comparison_and_the_stored_report(
    repository: SqliteRepository, tmp_path: Path
) -> None:
    run = backtest_run(SPEC, CHAMPION)
    fill_ready(repository, champion=CHAMPION, spec=SPEC, run=run)
    (tmp_path / "backtests" / run.run_id).mkdir(parents=True)
    (tmp_path / "backtests" / run.run_id / "report.md").write_text("# Kết quả", encoding="utf-8")

    view = backtest_view(
        repository=repository, run_id=run.run_id, backtests_dir=tmp_path / "backtests"
    )

    assert view.run == run
    assert view.report == "# Kết quả"
    assert view.champion_spec == CHAMPION
    assert [(row.horizon, row.improvement) for row in view.comparison] == [
        ("h5", 0.02),
        ("h20", 0.0),
    ]


def test_a_run_without_files_still_has_a_page(repository: SqliteRepository, tmp_path: Path) -> None:
    run = backtest_run(SPEC, CHAMPION).model_copy(update={"metrics": {}})
    fill_ready(repository, champion=CHAMPION, spec=SPEC, run=run)

    view = backtest_view(repository=repository, run_id=run.run_id, backtests_dir=tmp_path)

    assert (view.report, view.comparison, view.horizons) == (None, (), ())


@pytest.mark.parametrize("run_id", ["khong-co", "../db", str(uuid.UUID(int=1)), ""])
def test_an_unknown_run_is_not_found(
    repository: SqliteRepository, tmp_path: Path, run_id: str
) -> None:
    with pytest.raises(NotFoundError):
        backtest_view(repository=repository, run_id=run_id, backtests_dir=tmp_path)


@pytest.mark.parametrize("run_id", ["..", "../ngoai", "a/../../ngoai", "."])
def test_a_report_outside_the_directory_is_never_read(tmp_path: Path, run_id: str) -> None:
    directory = tmp_path / "backtests"
    (directory / "a").mkdir(parents=True)
    (tmp_path / "ngoai").mkdir()
    for place in (tmp_path, tmp_path / "ngoai", directory):
        (place / "report.md").write_text("bí mật", encoding="utf-8")

    assert read_report(directory, run_id) is None
