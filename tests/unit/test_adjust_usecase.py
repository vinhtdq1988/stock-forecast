"""`pipeline/adjust.py`: điều chỉnh giá, so với CafeF, ghi báo cáo."""

from collections.abc import Iterator
from datetime import date
from pathlib import Path
from typing import Any

import pytest

from stock_analysis.pipeline import adjust as usecase
from stock_analysis.pipeline.adjust import AdjustResult, run_adjust, suggest_actions
from tests.helpers.pipeline_world import SYMBOLS, World, create_world

WRONG = "- {symbol: MBB, ex_date: 2021-07-12, type: stock_dividend, ratio: 0.2}\n"


@pytest.fixture
def world(tmp_path: Path) -> Iterator[World]:
    built = create_world(tmp_path)
    built.ingest()
    yield built
    built.repository.close()


def adjust(world: World, **options: Any) -> AdjustResult:
    return run_adjust(
        world.sources(),
        repository=world.repository,
        config=world.config,
        calendar=world.calendar,
        clock=world.clock,
        reports_dir=world.reports,
        **options,
    )


def logged(world: World) -> dict[str, tuple[str, str | None]]:
    rows = world.repository.list_runs(step="adjust")
    return {r.symbol: (r.status, r.actions_hash) for r in rows}


def test_runs_without_any_declared_event(world: World) -> None:
    result = adjust(world)

    assert result.status == "ok"
    for item in result.symbols:
        assert item.verified == 0
        assert item.unverified > 0
        assert not world.repository.load_adjusted_bars(item.symbol).empty
        assert world.repository.load_mismatches(item.symbol)
    assert result.report_path == world.reports / "adjustment" / f"{result.run_id}.md"
    assert "chưa xác minh" in result.report_path.read_text(encoding="utf-8")


def test_a_successful_run_records_the_actions_hash(world: World) -> None:
    result = adjust(world)

    rows = logged(world)
    assert sorted(rows) == SYMBOLS
    for item in result.symbols:
        assert rows[item.symbol] == ("ok", item.actions_hash)
        assert item.actions_hash


def test_a_wrong_entry_is_reported_with_the_note_about_it(world: World) -> None:
    world.actions_file.write_text(WRONG, encoding="utf-8")
    day = date(2021, 7, 12)

    result = adjust(world, symbols=["MBB"], notes={("MBB", day): "đã kiểm, sẽ sửa"})

    mismatches = world.repository.load_mismatches("MBB")
    (wrong,) = [m for m in mismatches if m.kind == "price_mismatch"]
    assert (wrong.change_date, wrong.explanation) == (day, "đã kiểm, sẽ sửa")
    assert "đã kiểm, sẽ sửa" in result.report_path.read_text(encoding="utf-8")


def test_suggest_lists_unverified_days_and_writes_nothing(world: World) -> None:
    world.actions_file.write_text(
        "- {symbol: MBB, ex_date: 2021-07-12, type: stock_dividend, ratio: 0.35,"
        " source_ref: HOSE}\n",
        encoding="utf-8",
    )
    runs = len(world.repository.list_runs())

    found = suggest_actions(
        world.sources(),
        repository=world.repository,
        config=world.config,
        calendar=world.calendar,
        clock=world.clock,
    ).actions

    days = {(a.symbol, a.ex_date) for a in found}
    assert ("MBB", date(2021, 7, 12)) not in days
    assert len(days) == 76
    assert min(day for _, day in days) >= world.config.analysis.history_start
    assert len(world.repository.list_runs()) == runs
    assert world.repository.load_actions("MBB") == []
    assert world.repository.load_adjusted_bars("MBB").empty
    assert not world.reports.exists()


def test_one_failing_symbol_keeps_the_other_four(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    adjust(world)
    before = world.repository.load_adjusted_bars("VCB")
    compare = usecase.compare_adjusted

    def broken(own: Any, *args: Any, **kwargs: Any) -> Any:
        if own["symbol"].iloc[0] == "VCB":
            raise RuntimeError("hỏng VCB")
        return compare(own, *args, **kwargs)

    monkeypatch.setattr(usecase, "compare_adjusted", broken)
    world.actions_file.write_text(
        "- {symbol: VCB, ex_date: 2023-03-01, type: cash_dividend, amount: 5000}\n",
        encoding="utf-8",
    )

    result = adjust(world)

    assert result.status == "partial"
    assert {i.symbol for i in result.symbols if i.error} == {"VCB"}
    assert logged(world)["VCB"][0] == "failed"
    assert world.repository.load_adjusted_bars("VCB").equals(before)


def test_a_symbol_without_data_is_skipped(tmp_path: Path) -> None:
    world = create_world(tmp_path)

    result = adjust(world)

    assert result.status == "ok"
    assert {status for status, _ in logged(world).values()} == {"skipped"}
    world.repository.close()
