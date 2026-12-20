"""`pipeline/actions.py`: nạp, hợp nhất, lưu sự kiện và quy đổi phiên thiếu."""

from collections.abc import Iterator
from datetime import date
from pathlib import Path
from typing import Any

import pytest

from stock_analysis.pipeline.actions import current_actions_hashes
from stock_analysis.pipeline.quality import run_quality
from tests.helpers.pipeline_world import SYMBOLS, World, create_world

# Sáu phiên có ở file điều chỉnh nhưng thiếu ở file giá gốc.
MISSING = [date(2023, 1, day) for day in (5, 6, 9, 10, 11, 12)]
DECLARED = """
- symbol: VNM
  ex_date: 2024-09-24
  type: cash_dividend
  amount: 1500
- symbol: VNM
  ex_date: 2024-09-24
  type: cash_dividend
  amount: 950
"""
# Một cổ tức không có thật, sau các phiên quy đổi, nên làm đổi giá quy đổi.
EXTRA = """
- symbol: VCB
  ex_date: 2023-03-01
  type: cash_dividend
  amount: 5000
"""


@pytest.fixture
def world(tmp_path: Path) -> Iterator[World]:
    built = create_world(tmp_path)
    built.ingest()
    yield built
    built.repository.close()


def derived(world: World, symbol: str) -> dict[date, float]:
    bars = world.repository.load_bars(symbol)
    bars = bars[bars["derived"]]
    return dict(zip(bars["date"].dt.date, bars["close"], strict=True))


def tables(world: World) -> dict[str, list[tuple[Any, ...]]]:
    connection = world.repository.connection
    return {
        name: [tuple(row) for row in connection.execute(f"SELECT * FROM {name}")]
        for name in ("corporate_actions", "daily_bars", "daily_bars_history", "raw_files")
    }


def test_both_sources_are_merged_and_stored(world: World) -> None:
    world.actions_file.write_text(DECLARED, encoding="utf-8")

    result = world.load()

    assert [item.error for item in result.symbols] == [None] * 5
    stored = {(a.ex_date, a.type, a.seq) for a in world.repository.load_actions("VNM")}
    assert (date(2024, 9, 24), "cash_dividend", 2) in stored
    assert (date(2024, 9, 24), "inferred", 1) not in stored
    assert any(a.type == "inferred" for a in world.repository.load_actions("MBB"))


def test_running_twice_creates_no_duplicates(world: World) -> None:
    world.load()
    before = tables(world)

    again = world.load()

    assert tables(world) == before
    assert {(i.derived_inserted, i.derived_updated) for i in again.symbols} == {(0, 0)}


def test_sessions_missing_only_from_the_raw_file_are_derived(world: World) -> None:
    result = world.load()

    for symbol in SYMBOLS:
        assert list(derived(world, symbol)) == MISSING
    assert [i.derived_inserted for i in result.symbols] == [6] * 5


def test_changed_events_recompute_derived_prices_and_keep_history(world: World) -> None:
    world.load()
    before = derived(world, "VCB")
    world.actions_file.write_text(EXTRA, encoding="utf-8")

    result = world.load()

    after = derived(world, "VCB")
    assert all(after[day] > before[day] for day in MISSING)
    assert next(i for i in result.symbols if i.symbol == "VCB").derived_updated == 6
    history = world.repository.load_bar_history("VCB")
    assert history["reason"].tolist() == ["derived_recomputed"] * 6
    assert history["close"].tolist() == [before[day] for day in MISSING]


def test_preview_writes_nothing(world: World) -> None:
    before = tables(world)

    result = world.load(preview=True)

    assert tables(world) == before
    assert any(item.actions for item in result.symbols)


def test_the_hash_matches_the_one_computed_without_loading(world: World) -> None:
    world.actions_file.write_text(DECLARED, encoding="utf-8")

    result = world.load()

    hashes = current_actions_hashes(world.sources().manual, world.config, SYMBOLS)
    assert {i.symbol: i.actions_hash for i in result.symbols} == hashes
    assert hashes["VNM"] != hashes["MBB"]


def test_one_failing_symbol_keeps_the_others_and_leaves_no_partial_data(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    save = world.repository.save_symbol_actions

    def broken(symbol: str, actions: Any, changes: Any = None) -> None:
        if symbol == "VCB":
            raise RuntimeError("đĩa đầy")
        save(symbol, actions, changes)

    monkeypatch.setattr(world.repository, "save_symbol_actions", broken)

    result = world.load()

    errors = {item.symbol: item.error for item in result.symbols if item.error}
    assert list(errors) == ["VCB"]
    assert "đĩa đầy" in errors["VCB"]
    assert world.repository.load_actions("VCB") == []
    assert derived(world, "VCB") == {}
    assert derived(world, "MBB") != {}


def test_switching_inference_off_leaves_only_manual_events(world: World) -> None:
    actions = world.config.corporate_actions.model_copy(update={"infer_missing": False})
    world.config = world.config.model_copy(update={"corporate_actions": actions})
    world.actions_file.write_text(DECLARED, encoding="utf-8")

    world.load()

    assert world.repository.load_actions("MBB") == []
    assert len(world.repository.load_actions("VNM")) == 2


def test_quality_before_adjust_sees_no_jump_on_declared_event_days(world: World) -> None:
    world.actions_file.write_text(
        "- {symbol: MBB, ex_date: 2021-07-12, type: stock_dividend, ratio: 0.35}\n",
        encoding="utf-8",
    )

    run_quality(
        world.sources(),
        repository=world.repository,
        config=world.config,
        calendar=world.calendar,
        clock=world.clock,
        reports_dir=world.reports,
        symbols=["MBB"],
    )

    jumps = [i.date for i in world.repository.load_issues(symbol="MBB") if i.rule == "Q_PRICE_JUMP"]
    assert date(2021, 7, 12) not in jumps
