"""Đổi `model_spec_version`: dự báo cũ vẫn được chấm, thống kê hai cấu trúc không gộp (US5)."""

from collections.abc import Iterator
from datetime import date, datetime
from pathlib import Path
from typing import Any

import pandas as pd
import pytest

from stock_analysis.adapters.storage.artifacts import FileArtifactStore
from stock_analysis.config.version import model_spec_version
from stock_analysis.pipeline.auto_decision import decide
from stock_analysis.pipeline.scorecard import run_scorecard
from stock_analysis.pipeline.session_state import SessionState
from tests.helpers.analysis_world import app_context
from tests.helpers.clock import VIETNAM
from tests.helpers.pipeline_world import SYMBOLS, World, create_world
from tests.helpers.scorecard_rows import scored_rows, stable_forecasts, store_scored

SESSION = date(2024, 6, 28)
NEW_INDICATORS = ("log_return", "moments", "acf", "hurst", "zscore", "linreg", "ewma_vol")
OTHER_RUN = "00000000-0000-4000-8000-000000000002"


@pytest.fixture
def world(tmp_path: Path) -> Iterator[World]:
    created = create_world(tmp_path / "world")
    yield created
    created.repository.close()


def score(world: World) -> None:
    run_scorecard(
        repository=world.repository,
        artifacts=FileArtifactStore(world.directory / "artifacts"),
        config=world.config,
        clock=world.clock,
        code_version="abc123",
    )


def snapshots(world: World) -> dict[str, Any]:
    return {item.model_spec_version: item for item in world.repository.list_snapshots()}


def structures(world: World) -> tuple[str, str]:
    """Mã của cấu trúc mặc định (A) và của cấu trúc bật thêm `volume_wyckoff` (B)."""
    context = app_context(world)
    enabled = [item.id for item in context.config.analyzers if item.enabled]
    return context.variant_spec(enabled), context.variant_spec([*enabled, "volume_wyckoff"])


def test_old_forecasts_are_still_scored_and_the_two_structures_stay_apart(world: World) -> None:
    old, new = structures(world)
    assert old != new
    store_scored(world.repository, {old: scored_rows(stable_forecasts(70, seed=1), spec=old)})
    score(world)
    before = snapshots(world)[old].payload

    later = stable_forecasts(30, seed=2, start="2021-01-01")
    store_scored(world.repository, {new: scored_rows(later, spec=new)}, run_id=OTHER_RUN)
    score(world)

    found = snapshots(world)
    assert set(found) == {old, new}
    assert found[old].payload == before
    assert len(world.repository.scoring_rows(model_spec_version=old)) == 70
    assert len(world.repository.scoring_rows(model_spec_version=new)) == 30
    first, _ = world.repository.count_variants("exploration", adding=[old])
    second, _ = world.repository.count_variants("exploration", adding=[old, new])
    assert second == first + 1


def test_a_spec_changed_only_by_new_indicators_gets_its_own_scorecard(world: World) -> None:
    context = app_context(world)
    versions = context.component_versions()
    without = [v for v in versions if v.split("@")[0] not in NEW_INDICATORS]
    assert len(versions) - len(without) == len(NEW_INDICATORS)
    old = model_spec_version(context.config, without)
    new = context.model_spec_version
    assert old != new
    store_scored(
        world.repository,
        {
            old: scored_rows(stable_forecasts(70, seed=1), spec=old),
            new: scored_rows(stable_forecasts(30, seed=2, start="2021-01-01"), spec=new),
        },
    )

    score(world)

    found = snapshots(world)
    assert set(found) == {old, new}
    assert found[new].payload["cells"]


def test_after_the_spec_changes_a_forecast_session_is_not_done_yet(world: World) -> None:
    world.ingest()
    old, new = structures(world)
    frames = [
        stable_forecasts(1, seed=1, symbol=symbol, start=str(SESSION)).assign(horizon=horizon)
        for symbol in SYMBOLS
        for horizon in world.config.labels.horizons
    ]
    frame = pd.concat(frames, ignore_index=True)
    store_scored(world.repository, {old: scored_rows(frame, spec=old)})
    state = SessionState(world.repository, world.config)

    assert all(fact.live_horizons for fact in state.facts(SESSION, old))
    assert not any(fact.live_horizons for fact in state.facts(SESSION, new))
    decision = decide(
        # Thứ Bảy: triển khai vào ngày nghỉ, trước giờ mở cửa phiên kế tiếp.
        now=datetime(2024, 6, 29, 10, 0, tzinfo=VIETNAM),
        calendar=world.calendar,
        schedule=world.config.schedule,
        market=world.config.market_rules,
        horizons=world.config.labels.horizons,
        facts_of=lambda session: state.facts(session, new),
    )
    assert (decision.action, decision.session) == ("run", SESSION)
