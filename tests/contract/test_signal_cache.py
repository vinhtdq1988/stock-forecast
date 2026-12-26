"""Bộ đệm tín hiệu: có đệm và không đệm cho cùng kết quả (US6)."""

from collections.abc import Iterator
from datetime import date
from pathlib import Path
from typing import Any

import pandas as pd
import pytest

from stock_analysis.adapters.storage.signal_cache import FileSignalCache
from stock_analysis.core.bar_merge import merge_bars
from stock_analysis.core.ports import CachedSignals
from stock_analysis.pipeline import learn as module
from tests.helpers.backtest_world import LOADED_AT, BacktestWorld
from tests.helpers.learning_world import REFITS, learn, learning_world


@pytest.fixture
def world(tmp_path: Path) -> Iterator[BacktestWorld]:
    found = learning_world(tmp_path / "world")
    yield found
    found.repository.close()


@pytest.fixture
def computed(monkeypatch: pytest.MonkeyPatch) -> list[tuple[int, date]]:
    """Mỗi lần thật sự chạy phương pháp: (số mã, ngày đầu của khoảng được tính)."""
    calls: list[tuple[int, date]] = []
    real = module.run_signals

    def counted(factory: Any, data: Any, **arguments: Any) -> Any:
        calls.append((len(data), arguments["settings"].windows[0].start))
        return real(factory, data, **arguments)

    monkeypatch.setattr(module, "run_signals", counted)
    return calls


def cache_dir(world: BacktestWorld) -> Path:
    spec = world.context().model_spec_version
    return world.directory / "artifacts" / "cache" / "signals" / spec


def saved() -> CachedSignals:
    table = pd.DataFrame({"symbol": ["AAA"], "as_of_date": [date(2020, 1, 2)], "direction": [1]})
    return CachedSignals("spec", (("2020-01-01", "2020-01-31"),), date(2020, 1, 31), "abc", table)


def test_what_is_saved_is_read_back(tmp_path: Path) -> None:
    cache = FileSignalCache(tmp_path / "signals")

    assert cache.load("AAA") is None
    cache.save("AAA", saved())

    found = cache.load("AAA")
    assert found is not None
    assert (found.structure, found.spans, found.until, found.fingerprint) == (
        "spec",
        (("2020-01-01", "2020-01-31"),),
        date(2020, 1, 31),
        "abc",
    )
    pd.testing.assert_frame_equal(found.signals, saved().signals)
    assert [path.name for path in (tmp_path / "signals").iterdir()] == ["AAA.parquet"]


def test_a_broken_file_is_ignored(tmp_path: Path) -> None:
    cache = FileSignalCache(tmp_path)
    (tmp_path / "AAA.parquet").write_bytes(b"not parquet")

    assert cache.load("AAA") is None


def test_the_cache_gives_the_same_candidate_and_computes_only_new_days(
    world: BacktestWorld, computed: list[tuple[int, date]]
) -> None:
    first, second = REFITS[0], REFITS[1]
    learn(world, first, dry_run=True)
    computed.clear()

    warm = learn(world, second, dry_run=True)
    # Mọi ngày mới nằm trong cửa sổ khóa hoặc đã có trong đệm: không phải tính lại gì.
    assert computed == []
    for path in cache_dir(world).iterdir():
        path.write_bytes(b"broken")
    cold = learn(world, second, dry_run=True)

    assert computed == [(2, date(2020, 1, 1))]
    assert warm.result.state.state_id == cold.result.state.state_id


def test_only_days_after_the_cached_part_are_computed(
    world: BacktestWorld, computed: list[tuple[int, date]]
) -> None:
    learn(world, date(2020, 1, 31), dry_run=True)
    computed.clear()

    learn(world, date(2020, 2, 28), dry_run=True)

    assert [count for count, _ in computed] == [2]
    assert computed[0][1] > date(2020, 1, 20)


def test_a_changed_past_price_or_another_structure_is_computed_again(
    world: BacktestWorld, computed: list[tuple[int, date]]
) -> None:
    learn(world, REFITS[0], dry_run=True)
    computed.clear()
    bars = world.repository.load_bars("AAA")
    row = bars[bars["date"] == pd.Timestamp("2019-12-16")].copy()
    row[["open", "high", "low", "close"]] *= 1.01
    row["ingested_at"] = pd.Timestamp(LOADED_AT)
    world.repository.save_symbol_prices("AAA", merge_bars(bars, row), None)

    learn(world, REFITS[0], dry_run=True)
    assert computed == [(1, date(2020, 1, 1))]  # chỉ mã có giá đổi

    computed.clear()
    world.reload(aggregator={"p_min": 0.45})
    learn(world, REFITS[0], dry_run=True)
    assert computed == [(2, date(2020, 1, 1))]
