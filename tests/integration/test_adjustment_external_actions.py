"""Sự kiện doanh nghiệp từ nguồn ngoài đi qua `load_actions` và báo cáo điều chỉnh (FR-022)."""

from collections.abc import Iterator, Sequence
from dataclasses import dataclass, replace
from datetime import date
from pathlib import Path

import pytest

from stock_analysis.core.models import ActionBatch, CorporateAction
from stock_analysis.pipeline.actions import ActionSources, LoadedActions, load_actions
from stock_analysis.pipeline.adjust import run_adjust
from tests.helpers.pipeline_world import SYMBOLS, World, create_world

EX_DATE = date(2024, 9, 24)
MANUAL = """
- symbol: VNM
  ex_date: 2024-09-24
  type: cash_dividend
  amount: 1500
"""
NO_EVENTS_NOTE = "nguồn không có sự kiện"


@dataclass
class FakeExternal:
    """Nguồn sự kiện ngoài giả: trả đúng các sự kiện được đưa vào."""

    actions: tuple[CorporateAction, ...]
    id: str = "vendor_x"

    def load(self, symbols: Sequence[str]) -> ActionBatch:
        return ActionBatch(actions=tuple(a for a in self.actions if a.symbol in symbols))


def event(amount: float, symbol: str = "VNM", day: date = EX_DATE) -> CorporateAction:
    return CorporateAction(
        symbol=symbol, ex_date=day, type="cash_dividend", amount=amount, source="vendor_x"
    )


@pytest.fixture
def world(tmp_path: Path) -> Iterator[World]:
    built = create_world(tmp_path)
    built.ingest()
    yield built
    built.repository.close()


def sources(world: World, external: FakeExternal | None) -> ActionSources:
    return replace(world.sources(), external=external)


def load(world: World, external: FakeExternal | None) -> LoadedActions:
    return load_actions(
        sources(world, external),
        repository=world.repository,
        config=world.config,
        calendar=world.calendar,
        clock=world.clock,
        symbols=SYMBOLS,
    )


def test_an_external_event_is_stored_and_replaces_the_inferred_one(world: World) -> None:
    result = load(world, FakeExternal((event(1500),)))

    stored = {(a.ex_date, a.type, a.source) for a in world.repository.load_actions("VNM")}
    assert (EX_DATE, "cash_dividend", "vendor_x") in stored
    assert (EX_DATE, "inferred", "csv_cafef") not in stored
    assert result.conflicts == []
    assert [item.error for item in result.symbols] == [None] * 5


def test_a_conflict_with_a_manual_entry_uses_the_manual_one_and_is_collected(
    world: World,
) -> None:
    world.actions_file.write_text(MANUAL, encoding="utf-8")

    result = load(world, FakeExternal((event(1400),)))

    (conflict,) = result.conflicts
    assert "VNM" in conflict
    assert "1500" in conflict
    assert "1400" in conflict
    stored = [a for a in world.repository.load_actions("VNM") if a.ex_date == EX_DATE]
    assert [(a.source, a.amount) for a in stored] == [("manual", 1500)]


def test_a_changed_external_event_changes_the_hash_of_its_symbol_only(world: World) -> None:
    first = {i.symbol: i.actions_hash for i in load(world, FakeExternal((event(1500),))).symbols}
    again = {i.symbol: i.actions_hash for i in load(world, FakeExternal((event(1500),))).symbols}
    changed = {i.symbol: i.actions_hash for i in load(world, FakeExternal((event(1400),))).symbols}
    without = {i.symbol: i.actions_hash for i in load(world, None).symbols}

    assert first == again
    assert changed["VNM"] != first["VNM"]
    assert without["VNM"] != first["VNM"]
    assert {s: h for s, h in changed.items() if s != "VNM"} == {
        s: h for s, h in first.items() if s != "VNM"
    }


def test_no_external_source_runs_normally_and_says_so(world: World) -> None:
    result = load(world, None)

    assert [item.error for item in result.symbols] == [None] * 5
    assert result.conflicts == []
    assert any(NO_EVENTS_NOTE in note for note in result.notes)


def test_an_external_source_leaves_no_note_about_missing_events(world: World) -> None:
    result = load(world, FakeExternal(()))

    assert result.notes == []


def test_the_adjustment_report_lists_the_conflict(world: World) -> None:
    world.actions_file.write_text(MANUAL, encoding="utf-8")

    result = run_adjust(
        sources(world, FakeExternal((event(1400),))),
        repository=world.repository,
        config=world.config,
        calendar=world.calendar,
        clock=world.clock,
        reports_dir=world.reports,
    )

    text = result.report_path.read_text(encoding="utf-8")
    assert "Xung đột nguồn" in text
    assert "1400" in text


def test_the_adjustment_report_without_external_source_has_no_conflict_section(
    world: World,
) -> None:
    result = run_adjust(
        sources(world, None),
        repository=world.repository,
        config=world.config,
        calendar=world.calendar,
        clock=world.clock,
        reports_dir=world.reports,
    )

    text = result.report_path.read_text(encoding="utf-8")
    assert "Xung đột nguồn" not in text
