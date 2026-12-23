"""Nạp từ nguồn dự phòng: mỗi dòng giá ghi đúng nguồn trả file, phần thiếu là ghi chú (FR-021)."""

from collections.abc import Iterator
from datetime import date
from pathlib import Path

import pytest

from stock_analysis.core import run_context
from stock_analysis.core.models import RunRecord
from stock_analysis.pipeline.daily import DailyResult, run_daily
from stock_analysis.pipeline.ingest import IngestReport, run_ingest
from tests.helpers.analysis_world import app_context
from tests.helpers.pipeline_world import SYMBOLS, World, create_world
from tests.helpers.scripted_source import ScriptedSource, backup_source, with_source

SESSION = date(2024, 6, 28)  # thứ Sáu; dữ liệu mẫu của cả 5 mã có đến ngày này


@pytest.fixture
def world(tmp_path: Path) -> Iterator[tuple[World, ScriptedSource, ScriptedSource]]:
    created, primary = with_source(create_world(tmp_path / "world"), tmp_path / "files")
    created.clock.set(created.clock.now().replace(year=2024, month=6, day=28, hour=22))
    yield created, primary, backup_source(created, tmp_path / "backup-files")
    created.repository.close()


def ingest(
    world: World, primary: ScriptedSource, *fallbacks: ScriptedSource, **changes: object
) -> IngestReport:
    return run_ingest(
        source=primary,
        fallbacks=fallbacks,
        repository=world.repository,
        config=world.config,
        clock=world.clock,
        calendar=world.calendar,
        paths=None,
        **changes,  # type: ignore[arg-type]  # test truyền thêm tùy chọn
    )


def ingest_rows(world: World) -> list[RunRecord]:
    return list(world.repository.list_runs(step="ingest"))


def test_every_bar_keeps_the_source_that_really_returned_the_file(
    world: tuple[World, ScriptedSource, ScriptedSource],
) -> None:
    created, primary, backup = world
    primary.fail(SESSION)
    backup.publish(SESSION)

    report = ingest(created, primary, backup)

    assert report.status == "ok"
    assert report.source_id == "backup"
    assert [a.source_id for a in report.attempts] == ["csv_cafef", "backup"]
    for symbol in SYMBOLS:
        bars = created.repository.load_bars(symbol)
        assert not bars.empty
        assert set(bars["source"]) == {"backup"}
    assert not created.repository.load_index_bars("VNINDEX").empty


def test_a_backup_without_indices_or_adjusted_prices_leaves_notes_not_errors(
    world: tuple[World, ScriptedSource, ScriptedSource],
) -> None:
    created, primary, backup = world
    primary.fail(SESSION)
    backup.publish(SESSION, omit=("index", "adjusted"))

    report = ingest(created, primary, backup)

    assert report.status == "ok"
    assert all(not item.errors for item in report.items)
    assert report.notes == ["nguồn không có file giá điều chỉnh", "nguồn không có file chỉ số"]
    assert not created.repository.load_bars("VCB").empty
    assert created.repository.load_index_bars("VNINDEX").empty


def test_the_run_row_records_the_source_used_and_what_was_missing(
    world: tuple[World, ScriptedSource, ScriptedSource],
) -> None:
    created, primary, backup = world
    primary.fail(SESSION)
    backup.publish(SESSION, omit=("index",))

    ingest(created, primary, backup)

    rows = ingest_rows(created)
    assert {row.symbol for row in rows} >= set(SYMBOLS)
    for row in rows:
        assert row.status == "ok"
        assert row.message is not None
        assert "nguồn: backup" in row.message
        assert "nguồn không có file chỉ số" in row.message
        assert row.target_session == SESSION


def test_the_primary_source_alone_leaves_no_provenance_note(
    world: tuple[World, ScriptedSource, ScriptedSource],
) -> None:
    created, primary, backup = world
    primary.publish(SESSION)

    report = ingest(created, primary, backup)

    assert report.source_id == "csv_cafef"
    assert report.notes == []
    assert backup.calls == 0
    assert set(created.repository.load_bars("VCB")["source"]) == {"csv_cafef"}


def test_not_published_waits_and_never_asks_the_backup(
    world: tuple[World, ScriptedSource, ScriptedSource],
) -> None:
    created, primary, backup = world
    backup.publish(SESSION)

    report = ingest(created, primary, backup)

    assert report.status == "waiting"
    assert backup.calls == 0
    assert created.repository.load_bars("VCB").empty


def test_every_source_failing_reports_each_reason_and_loads_nothing(
    world: tuple[World, ScriptedSource, ScriptedSource],
) -> None:
    created, primary, backup = world
    primary.fail(SESSION, "HTTP 503")
    backup.fail(SESSION, "hết hạn mức")

    report = ingest(created, primary, backup)

    assert report.status == "failed"
    assert report.message is not None
    assert "csv_cafef: HTTP 503" in report.message
    assert "backup: hết hạn mức" in report.message
    assert created.repository.load_bars("VCB").empty


def test_no_fallbacks_behaves_as_before(
    world: tuple[World, ScriptedSource, ScriptedSource],
) -> None:
    created, primary, _ = world
    primary.fail(SESSION, "HTTP 503")

    report = ingest(created, primary)

    assert report.status == "failed"
    assert report.message == "HTTP 503"


def daily(
    world: World, primary: ScriptedSource, *fallbacks: ScriptedSource, **changes: object
) -> DailyResult:
    run_context.start_run()
    setup = app_context(world).analysis_setup()
    return run_daily(
        setup,
        source=primary,
        fallbacks=fallbacks,
        repository=world.repository,
        sources=world.sources(),
        calendar=world.calendar,
        clock=world.clock,
        reports_dir=world.reports,
        session=SESSION,
        **changes,  # type: ignore[arg-type]  # test truyền thêm tùy chọn
    )


def test_daily_with_a_failed_primary_and_a_good_backup_still_forecasts(
    world: tuple[World, ScriptedSource, ScriptedSource],
) -> None:
    created, primary, backup = world
    primary.fail(SESSION)
    backup.publish(SESSION)

    result = daily(created, primary, backup)

    assert result.status == "ok", result.message
    assert result.ingest.source_id == "backup"
    forecasts = created.repository.load_forecasts()
    assert sorted((f.symbol, f.horizon) for f in forecasts) == sorted(
        (symbol, horizon) for symbol in SYMBOLS for horizon in ("h5", "h20")
    )


def test_daily_not_published_still_waits_and_does_not_ask_the_backup(
    world: tuple[World, ScriptedSource, ScriptedSource],
) -> None:
    created, primary, backup = world
    backup.publish(SESSION)

    result = daily(created, primary, backup)

    assert result.status == "waiting"
    assert backup.calls == 0
    assert created.repository.load_forecasts() == []


def test_daily_without_fallbacks_runs_exactly_as_before(
    world: tuple[World, ScriptedSource, ScriptedSource],
) -> None:
    created, primary, _ = world
    primary.fail(SESSION, "HTTP 503")

    result = daily(created, primary)

    assert result.status == "failed"
    assert result.message == "HTTP 503"
