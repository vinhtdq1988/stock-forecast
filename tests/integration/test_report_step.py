"""Bước `report`: ghi nguyên tử, tạo lại khi chạy lại, bù giải thích, cô lập lỗi (FR-013)."""

from collections.abc import Callable, Iterator
from datetime import date, datetime, time
from pathlib import Path

import pytest

from stock_analysis.adapters.storage.run_lock import FileRunLock
from stock_analysis.adapters.storage.sqlite.repository import SqliteRepository
from stock_analysis.cli.composition import AppContext, load_builtin_plugins
from stock_analysis.config.version import read_versioned_files
from stock_analysis.core import run_context
from stock_analysis.core.models import LANGUAGES
from stock_analysis.pipeline.auto import AutoResult, run_auto
from stock_analysis.pipeline.report import ReportResult
from stock_analysis.pipeline.steps import PostStep, StepContext, StepOutcome
from tests.helpers.analysis_world import app_context
from tests.helpers.bars import rising
from tests.helpers.clock import VIETNAM, FakeClock
from tests.helpers.pipeline_world import ROOT, World, create_world
from tests.helpers.plugins import isolated_plugins
from tests.helpers.report_world import (
    GENERATED_AT,
    SESSION,
    config,
    default_forecasts,
    open_repository,
    store,
    symbols,
)
from tests.helpers.scripted_source import with_source

BARS = rising(1200).reset_index()
RUN_DAY = SESSION.isoformat()


@pytest.fixture
def repository(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[SqliteRepository]:
    with isolated_plugins():
        found = open_repository(tmp_path / "db")
        monkeypatch.setattr(found, "load_bars", lambda symbol: BARS)
        try:
            yield found
        finally:
            found.close()


@pytest.fixture
def context(repository: SqliteRepository, tmp_path: Path) -> AppContext:
    load_builtin_plugins()
    settings = config()
    return AppContext(
        config=settings,
        files=read_versioned_files(settings, base_dir=ROOT),
        clock=FakeClock(GENERATED_AT),
        repository=repository,
        base_dir=tmp_path,
    )


def daily_dir(context: AppContext) -> Path:
    return context.reports_dir / "daily" / RUN_DAY


def relative_files(context: AppContext) -> set[str]:
    base = daily_dir(context)
    return {path.relative_to(base).as_posix() for path in base.rglob("*") if path.is_file()}


def test_the_report_is_written_for_both_languages_and_formats_with_figures(
    context: AppContext, repository: SqliteRepository
) -> None:
    store(repository, default_forecasts())

    result = context.report(session=SESSION)

    assert result.errors == {}
    expected = set()
    for lang in LANGUAGES:
        expected |= {f"{lang}/report.md", f"{lang}/report.html"}
        for symbol in symbols():
            expected |= {f"{lang}/figures/{symbol}.svg", f"{lang}/figures/{symbol}.png"}
    assert relative_files(context) == expected
    assert result.directory == daily_dir(context)
    assert not (daily_dir(context).parent / f"{RUN_DAY}.tmp").exists()


def test_running_again_on_the_same_day_recreates_the_report(
    context: AppContext, repository: SqliteRepository
) -> None:
    store(repository, default_forecasts())
    context.report(session=SESSION)
    stray = daily_dir(context) / "vi" / "stray.txt"
    stray.write_text("cũ", encoding="utf-8")
    first = relative_files(context)

    context.report(session=SESSION)

    assert not stray.exists()
    assert relative_files(context) == first - {"vi/stray.txt"}


def test_a_symbol_without_enough_prices_has_no_figure_but_the_report_is_still_written(
    context: AppContext, repository: SqliteRepository, monkeypatch: pytest.MonkeyPatch
) -> None:
    store(repository, default_forecasts())
    monkeypatch.setattr(repository, "load_bars", lambda symbol: BARS.head(10))

    result = context.report(session=SESSION)

    assert result.errors == {}
    assert relative_files(context) == {
        f"{lang}/report.{ext}" for lang in LANGUAGES for ext in ("md", "html")
    }


def test_explanations_that_are_missing_are_backfilled_before_the_report_is_built(
    context: AppContext, repository: SqliteRepository
) -> None:
    forecasts = default_forecasts()
    store(repository, forecasts, with_explanations=False)
    assert repository.load_explanations([item.forecast_id or "" for item in forecasts]) == []

    result = context.report(session=SESSION)

    assert result.explanations_added == len(forecasts) * len(LANGUAGES)
    saved = repository.load_explanations([item.forecast_id or "" for item in forecasts])
    assert len(saved) == len(forecasts) * len(LANGUAGES)
    assert all(item.backfilled for item in saved)
    again = context.report(session=SESSION)
    assert again.explanations_added == 0


def test_one_failing_exporter_does_not_cost_the_others_and_is_reported(
    context: AppContext, repository: SqliteRepository
) -> None:
    store(repository, default_forecasts())

    class Broken:
        version = "1"

        def export(self, *args: object, **kwargs: object) -> list[Path]:
            raise OSError("kênh hỏng giả")

    result = context.report(session=SESSION, exporters=[("broken", Broken()), *context.exporters()])

    assert set(result.errors) == {"broken:vi", "broken:en"}
    assert "kênh hỏng giả" in result.errors["broken:vi"]
    assert {"vi/report.md", "en/report.html"} <= relative_files(context)


def test_post_steps_are_monitor_then_report(context: AppContext) -> None:
    assert [step.name for step in context.post_steps()] == ["monitor", "report"]


def step_context() -> StepContext:
    return StepContext(SESSION, "run-report", "manual", notify=True, symbols=tuple(symbols()))


def test_the_report_post_step_writes_the_report_of_its_session(
    context: AppContext, repository: SqliteRepository
) -> None:
    store(repository, default_forecasts())
    [report] = [step for step in context.post_steps() if step.name == "report"]

    outcome = report.run(step_context())

    assert "report:" in outcome.message
    assert (daily_dir(context) / "vi" / "report.md").is_file()


FRIDAY = date(2024, 6, 28)


def run_auto_with(
    tmp_path: Path, steps: Callable[[AppContext], list[PostStep]]
) -> tuple[World, AutoResult]:
    """Một phiên `run_auto` trên dữ liệu mẫu, chỉ với các bước phụ do `steps` chọn."""
    world, source = with_source(create_world(tmp_path / "world"), tmp_path / "files")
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
        post_steps=steps(app),
    )
    return world, result


def test_a_failing_report_leaves_the_forecasts_and_the_daily_status_alone(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(self: AppContext, **changes: object) -> ReportResult:
        raise RuntimeError("báo cáo hỏng giả")

    monkeypatch.setattr(AppContext, "report", broken)

    world, result = run_auto_with(
        tmp_path, lambda app: [step for step in app.post_steps() if step.name == "report"]
    )

    try:
        assert result.daily is not None
        assert (result.status, result.daily.status) == ("ok", "ok")
        assert len(world.repository.load_forecasts()) == 10
        [row] = list(world.repository.list_runs(step="report"))
        assert row.status == "failed"
        assert "báo cáo hỏng giả" in (row.message or "")
        assert [(step.name, step.status) for step in result.daily.post_steps] == [
            ("report", "failed")
        ]
    finally:
        world.repository.close()


def test_run_auto_runs_the_report_step_and_records_it(tmp_path: Path) -> None:
    reports = tmp_path / "reports"

    def steps(app: AppContext) -> list[PostStep]:
        return [
            PostStep(
                "report",
                lambda context: StepOutcome(
                    app.report(session=context.session, reports_dir=reports).summary
                ),
            )
        ]

    world, result = run_auto_with(tmp_path, steps)

    try:
        assert result.daily is not None
        assert [(step.name, step.status) for step in result.daily.post_steps] == [("report", "ok")]
        [row] = list(world.repository.list_runs(step="report"))
        assert (row.status, row.target_session) == ("ok", FRIDAY)
        assert (reports / "daily" / FRIDAY.isoformat() / "vi" / "report.md").is_file()
        assert (reports / "daily" / FRIDAY.isoformat() / "en" / "report.html").is_file()
        assert len(world.repository.load_forecasts()) == 10
    finally:
        world.repository.close()
