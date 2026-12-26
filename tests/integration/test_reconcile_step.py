"""Bước phụ `reconcile`: chỉ bật khi có nguồn dự phòng, cô lập lỗi, chạy bù không gọi mạng."""

from datetime import date, datetime, time
from pathlib import Path
from typing import Any

import pytest

from stock_analysis.adapters.storage.run_lock import FileRunLock
from stock_analysis.cli.composition import AppContext
from stock_analysis.core import run_context
from stock_analysis.pipeline.auto import AutoResult, run_auto
from stock_analysis.pipeline.reconcile import ReconcileOutcome
from stock_analysis.pipeline.steps import PostStep, StepContext
from tests.helpers.analysis_world import app_context
from tests.helpers.clock import VIETNAM
from tests.helpers.pipeline_world import SYMBOLS, World, create_world
from tests.helpers.scripted_source import with_source

FRIDAY = date(2024, 6, 28)


def with_fallback(world: World, *names: str, enabled: bool = True) -> World:
    settings = world.config.data_source.model_copy(update={"fallback": names})
    reconcile = world.config.reconcile.model_copy(update={"enabled": enabled})
    world.config = world.config.model_copy(update={"data_source": settings, "reconcile": reconcile})
    return world


def names(world: World) -> list[str]:
    return [step.name for step in app_context(world).post_steps()]


def test_it_is_off_without_a_fallback_source(tmp_path: Path) -> None:
    world = create_world(tmp_path / "world")
    try:
        assert world.config.reconcile.enabled
        assert names(world) == ["monitor", "report"]
    finally:
        world.repository.close()


def test_it_is_off_when_reconcile_is_disabled(tmp_path: Path) -> None:
    world = with_fallback(create_world(tmp_path / "world"), "backup", enabled=False)
    try:
        assert names(world) == ["monitor", "report"]
    finally:
        world.repository.close()


def test_it_runs_before_monitor_when_a_fallback_source_is_configured(tmp_path: Path) -> None:
    world = with_fallback(create_world(tmp_path / "world"), "backup")
    try:
        assert names(world) == ["reconcile", "monitor", "report"]
    finally:
        world.repository.close()


def recording(monkeypatch: pytest.MonkeyPatch, *, fail: bool = False) -> list[dict[str, Any]]:
    calls: list[dict[str, Any]] = []

    def fake(self: AppContext, **changes: Any) -> ReconcileOutcome:
        calls.append(changes)
        if fail:
            raise RuntimeError("đối chiếu hỏng giả")
        return ReconcileOutcome(run_id="r")

    monkeypatch.setattr(AppContext, "reconcile", fake)
    return calls


def reconcile_step(world: World) -> PostStep:
    [step] = [s for s in app_context(world).post_steps() if s.name == "reconcile"]
    return step


def test_a_catch_up_run_never_fetches_and_a_live_run_fetches_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    world = with_fallback(create_world(tmp_path / "world"), "backup")
    calls = recording(monkeypatch)
    try:
        step = reconcile_step(world)
        step.run(StepContext(FRIDAY, "run", "auto", notify=False, symbols=tuple(SYMBOLS)))
        step.run(StepContext(FRIDAY, "run", "auto", notify=True, symbols=tuple(SYMBOLS)))
    finally:
        world.repository.close()

    assert [call["fetch"] for call in calls] == [False, True]
    assert all(call["date_to"] == FRIDAY for call in calls)


def run_with_reconcile(tmp_path: Path) -> tuple[World, AutoResult]:
    created, source = with_source(create_world(tmp_path / "world"), tmp_path / "files")
    world = with_fallback(created, "backup")
    source.publish(FRIDAY)
    world.clock.set(datetime.combine(FRIDAY, time(22), VIETNAM))
    run_context.start_run()
    app = app_context(world)
    result = run_auto(
        app.champion_setups(),
        config=app.config,
        source=source,
        repository=world.repository,
        sources=world.sources(),
        calendar=world.calendar,
        clock=world.clock,
        lock=FileRunLock(tmp_path / "run.lock"),
        reports_dir=world.reports,
        post_steps=[step for step in app.post_steps() if step.name == "reconcile"],
    )
    return world, result


def test_a_failing_reconcile_leaves_the_forecasts_and_the_daily_status_alone(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    recording(monkeypatch, fail=True)

    world, result = run_with_reconcile(tmp_path)

    try:
        assert result.daily is not None
        assert (result.status, result.daily.status) == ("ok", "ok")
        assert len(world.repository.load_forecasts()) == 10
        [row] = list(world.repository.list_runs(step="reconcile"))
        assert row.status == "failed"
        assert "đối chiếu hỏng giả" in (row.message or "")
        assert [(s.name, s.status) for s in result.daily.post_steps] == [("reconcile", "failed")]
    finally:
        world.repository.close()
