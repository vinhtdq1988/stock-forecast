"""`reprocess` từ kho thô của nhiều nguồn cho đúng kết quả như lần nạp ban đầu (FR-021)."""

from collections.abc import Iterator
from datetime import date, datetime, timedelta
from pathlib import Path

import pandas as pd
import pytest

from stock_analysis.pipeline.ingest import run_ingest
from stock_analysis.pipeline.reprocess import reprocess
from tests.helpers.clock import VIETNAM
from tests.helpers.pipeline_world import SYMBOLS, World, create_world
from tests.helpers.scripted_source import ScriptedSource, backup_source, with_source

THURSDAY, FRIDAY = date(2024, 6, 27), date(2024, 6, 28)


@pytest.fixture
def world(tmp_path: Path) -> Iterator[tuple[World, ScriptedSource, ScriptedSource]]:
    created, primary = with_source(create_world(tmp_path / "world"), tmp_path / "files")
    yield created, primary, backup_source(created, tmp_path / "backup-files")
    created.repository.close()


def ingest_at(world: World, primary: ScriptedSource, backup: ScriptedSource, day: date) -> None:
    world.clock.set(datetime(day.year, day.month, day.day, 22, tzinfo=VIETNAM))
    run_ingest(
        source=primary,
        fallbacks=[backup],
        repository=world.repository,
        config=world.config,
        clock=world.clock,
        calendar=world.calendar,
        paths=None,
    )
    world.clock.advance(timedelta(minutes=1))


def two_sessions(world: World, primary: ScriptedSource, backup: ScriptedSource) -> None:
    """Thứ Năm lấy từ nguồn dự phòng (nguồn chính lỗi); thứ Sáu CafeF phủ lên."""
    primary.fail(THURSDAY)
    backup.publish(THURSDAY)
    ingest_at(world, primary, backup, THURSDAY)
    primary.publish(FRIDAY)
    ingest_at(world, primary, backup, FRIDAY)


def snapshot(world: World) -> dict[str, pd.DataFrame]:
    bars = {s: world.repository.load_bars(s).reset_index(drop=True) for s in SYMBOLS}
    return {**bars, "history": world.repository.load_bar_history("VCB")}


def wipe(world: World) -> None:
    world.repository.connection.execute("DELETE FROM daily_bars")
    world.repository.connection.execute("DELETE FROM daily_bars_history")
    world.repository.connection.commit()


def rebuild(
    world: World, primary: ScriptedSource, backup: ScriptedSource, **changes: object
) -> None:
    reprocess(
        source=primary,
        raw_store=world.store,
        repository=world.repository,
        config=world.config,
        clock=world.clock,
        **changes,  # type: ignore[arg-type]  # test truyền thêm tùy chọn
    )


def test_the_first_load_really_mixes_two_sources(
    world: tuple[World, ScriptedSource, ScriptedSource],
) -> None:
    created, primary, backup = world

    two_sessions(created, primary, backup)

    sources = set(created.repository.load_bars("VCB")["source"])
    assert sources == {"backup", "csv_cafef"}


def test_rebuilding_from_every_source_gives_the_same_tables_as_the_first_load(
    world: tuple[World, ScriptedSource, ScriptedSource],
) -> None:
    created, primary, backup = world
    two_sessions(created, primary, backup)
    before = snapshot(created)
    wipe(created)

    rebuild(created, primary, backup, readers={primary.id: primary, backup.id: backup})

    after = snapshot(created)
    assert before.keys() == after.keys()
    for name, frame in before.items():
        pd.testing.assert_frame_equal(frame, after[name], check_like=True, obj=name)


def test_choosing_a_source_rebuilds_only_from_its_files(
    world: tuple[World, ScriptedSource, ScriptedSource],
) -> None:
    created, primary, backup = world
    two_sessions(created, primary, backup)
    wipe(created)

    rebuild(created, primary, backup)

    assert set(created.repository.load_bars("VCB")["source"]) == {"csv_cafef"}
