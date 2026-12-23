"""`run_reconcile`: đọc kho thô của hai nguồn, so, lưu kết quả, ghi báo cáo (FR-023)."""

from collections.abc import Iterator
from datetime import date
from pathlib import Path

import pytest

from stock_analysis.pipeline.reconcile import ReconcileOutcome, run_reconcile
from tests.helpers.pipeline_world import SYMBOLS, World, create_world
from tests.helpers.scripted_source import ScriptedSource, backup_source, with_source

SESSION = date(2024, 6, 28)  # thứ Sáu; dữ liệu mẫu của cả 5 mã có đến ngày này


@pytest.fixture
def world(tmp_path: Path) -> Iterator[tuple[World, ScriptedSource, ScriptedSource]]:
    created, primary = with_source(create_world(tmp_path / "world"), tmp_path / "files")
    created.clock.set(created.clock.now().replace(year=2024, month=6, day=28, hour=22))
    yield created, primary, backup_source(created, tmp_path / "backup-files")
    created.repository.close()


def reconcile(
    world: World, sources: list[ScriptedSource], tmp_path: Path, **changes: object
) -> ReconcileOutcome:
    return run_reconcile(
        sources=sources,
        store=world.store,
        repository=world.repository,
        config=world.config,
        calendar=world.calendar,
        clock=world.clock,
        reports_dir=tmp_path / "reports",
        **changes,  # type: ignore[arg-type]  # test truyền thêm tùy chọn
    )


def test_two_sources_with_the_same_data_pass_for_every_symbol(
    world: tuple[World, ScriptedSource, ScriptedSource], tmp_path: Path
) -> None:
    created, primary, backup = world
    primary.publish(SESSION)
    backup.publish(SESSION)
    primary.fetch(SESSION)
    backup.fetch(SESSION)

    outcome = reconcile(created, [primary, backup], tmp_path)

    assert sorted(r.symbol for r in outcome.results) == sorted(SYMBOLS)
    assert {r.verdict for r in outcome.results} == {"PASS"}
    assert all(r.compared == 20 for r in outcome.results)
    assert outcome.errors == {}
    saved = created.repository.latest_results("VCB")
    assert [(r.source_a, r.source_b, r.run_id) for r in saved] == [
        ("csv_cafef", "backup", outcome.run_id)
    ]


def test_a_missing_day_is_reported_and_the_report_is_written(
    world: tuple[World, ScriptedSource, ScriptedSource], tmp_path: Path
) -> None:
    created, primary, backup = world
    primary.publish(SESSION)
    backup.publish(SESSION, missing=[("VCB", date(2024, 6, 26)), ("VCB", date(2024, 6, 27))])
    primary.fetch(SESSION)
    backup.fetch(SESSION)

    outcome = reconcile(created, [primary, backup], tmp_path)

    vcb = next(r for r in outcome.results if r.symbol == "VCB")
    assert (vcb.only_a, vcb.only_b, vcb.close_mismatch) == (2, 0, 0)
    assert vcb.verdict == "FAIL"  # 2/20 = 10% > 5%
    assert {r.verdict for r in outcome.results if r.symbol != "VCB"} == {"PASS"}
    assert outcome.failed == 1
    report = tmp_path / "reports" / "reconcile" / f"{outcome.run_id}.md"
    assert outcome.report_path == report
    assert "VCB" in report.read_text(encoding="utf-8")


def test_it_does_not_read_the_daily_bars_table(
    world: tuple[World, ScriptedSource, ScriptedSource], tmp_path: Path
) -> None:
    created, primary, backup = world
    primary.publish(SESSION)
    backup.publish(SESSION)
    primary.fetch(SESSION)
    backup.fetch(SESSION)
    assert created.repository.load_bars("VCB").empty  # chưa nạp gì vào daily_bars

    outcome = reconcile(created, [primary, backup], tmp_path)

    assert len(outcome.results) == len(SYMBOLS)
    assert created.repository.load_bars("VCB").empty


def test_a_source_without_files_does_not_break_the_other_pairs(
    world: tuple[World, ScriptedSource, ScriptedSource], tmp_path: Path
) -> None:
    created, primary, backup = world
    empty = backup_source(created, tmp_path / "empty-files", "empty")
    primary.publish(SESSION)
    backup.publish(SESSION)
    primary.fetch(SESSION)
    backup.fetch(SESSION)

    outcome = reconcile(created, [primary, backup, empty], tmp_path)

    assert {(r.source_a, r.source_b) for r in outcome.results} == {("csv_cafef", "backup")}
    assert len(outcome.results) == len(SYMBOLS)
    assert "empty" in outcome.errors


def test_a_failing_fetch_of_one_source_is_an_error_not_a_crash(
    world: tuple[World, ScriptedSource, ScriptedSource], tmp_path: Path
) -> None:
    created, primary, backup = world
    primary.publish(SESSION)
    primary.fetch(SESSION)
    backup.fail(SESSION, "HTTP 503")

    outcome = reconcile(created, [primary, backup], tmp_path, fetch=True)

    assert outcome.results == []
    assert "HTTP 503" in outcome.errors["backup"]


def test_the_symbols_option_limits_the_comparison(
    world: tuple[World, ScriptedSource, ScriptedSource], tmp_path: Path
) -> None:
    created, primary, backup = world
    for source in (primary, backup):
        source.publish(SESSION)
        source.fetch(SESSION)

    outcome = reconcile(created, [primary, backup], tmp_path, symbols=["VCB", "VNM"])

    assert sorted(r.symbol for r in outcome.results) == ["VCB", "VNM"]


# --- số yêu cầu mạng (T096) ---------------------------------------------------------------


def test_fetch_makes_one_request_per_source_whatever_the_number_of_symbols_or_sessions(
    world: tuple[World, ScriptedSource, ScriptedSource], tmp_path: Path
) -> None:
    created, primary, backup = world
    primary.publish(SESSION)
    backup.publish(SESSION)

    reconcile(created, [primary, backup], tmp_path, fetch=True)
    after_all = (primary.calls, backup.calls)
    reconcile(created, [primary, backup], tmp_path, fetch=True, symbols=["VCB"])
    after_one = (primary.calls, backup.calls)

    assert after_all == (1, 1)
    assert after_one == (2, 2)  # thêm đúng một yêu cầu mỗi nguồn, dù chỉ còn một mã


def test_without_fetch_there_is_no_request(
    world: tuple[World, ScriptedSource, ScriptedSource], tmp_path: Path
) -> None:
    created, primary, backup = world
    for source in (primary, backup):
        source.publish(SESSION)
        source.fetch(SESSION)
    before = (primary.calls, backup.calls)

    reconcile(created, [primary, backup], tmp_path)

    assert (primary.calls, backup.calls) == before
