"""Challenger chạy sau champion, và lỗi của nó không chạm tới champion (spec 003, US1)."""

from collections.abc import Iterator
from datetime import date, datetime, time
from pathlib import Path
from typing import Any

import pytest

from stock_analysis.adapters.storage.run_lock import FileRunLock
from stock_analysis.core import run_context
from stock_analysis.core.challenger import Challenger, ChallengerEvent
from stock_analysis.core.models import Alert, Experiment
from stock_analysis.pipeline.auto import AutoResult, run_auto
from stock_analysis.pipeline.challengers import ChallengerRun, run_challengers
from stock_analysis.pipeline.steps import PostStep, StepContext, StepOutcome
from stock_analysis.reporting.daily_report import DailyReportData, build_daily_report
from tests.helpers.analysis_world import app_context
from tests.helpers.clock import VIETNAM
from tests.helpers.pipeline_world import create_world
from tests.helpers.scripted_source import with_source

FRIDAY = date(2024, 6, 28)
EVENING = datetime.combine(FRIDAY, time(22), VIETNAM)
GOOD = {"aggregator": {"p_min": 0.5}}
OTHER = {"aggregator": {"p_min": 0.55}}
BROKEN = {"analyzers": [{"id": "khong-co", "enabled": True, "weight": 1.0}]}


class Shadow:
    """Một kho có giá đến thứ Sáu, chạy bằng `run_auto` với các challenger đang mở trong kho."""

    def __init__(self, directory: Path) -> None:
        self.world, self.source = with_source(
            create_world(directory / "world"), directory / "files"
        )
        self.lock = FileRunLock(directory / "run.lock")
        self.source.publish(FRIDAY)

    def add(self, name: str, overlay: dict[str, Any], *, spec: str | None = None) -> str:
        """Mở một challenger; `spec` khác spec thật thì giả như cấu hình gốc đã đổi."""
        app = app_context(self.world)
        found = spec or app.with_overlay(overlay).model_spec_version
        now = self.world.clock.now()
        self.world.repository.create_experiment(
            Experiment(experiment_id=name, registered_at=now, hypothesis="h", success_criteria="c")
        )
        self.world.repository.save_challenger(
            Challenger(
                model_spec_version=found, experiment_id=name, overlay=overlay, created_at=now
            ),
            ChallengerEvent(
                model_spec_version=found, experiment_id=name, kind="opened", actor="vinh", at=now
            ),
        )
        return found

    def run(self, **changes: Any) -> AutoResult:
        self.world.clock.set(EVENING)
        run_context.start_run()
        app = app_context(self.world)
        return run_auto(
            app.champion_setups(),
            config=app.config,
            source=self.source,
            repository=self.world.repository,
            sources=self.world.sources(),
            calendar=self.world.calendar,
            clock=self.world.clock,
            lock=self.lock,
            reports_dir=self.world.reports,
            challengers=app.challengers(),
            **changes,
        )

    def failures(self) -> list[Alert]:
        return [a for a in self.world.repository.list_alerts() if a.kind == "challenger_failed"]


@pytest.fixture
def shadow(tmp_path: Path) -> Iterator[Shadow]:
    found = Shadow(tmp_path)
    yield found
    found.world.repository.close()


def test_a_challenger_runs_after_every_champion_forecast_is_stored(shadow: Shadow) -> None:
    spec = shadow.add("thu", GOOD)

    result = shadow.run()

    repository = shadow.world.repository
    assert result.status == "ok"
    champion, challenger = repository.load_forecasts(), repository.load_forecasts(role="challenger")
    assert len(champion) == len(challenger) == 10
    assert {(f.model_spec_version, f.experiment_id) for f in challenger} == {(spec, "thu")}
    assert all(f.live_eligible for f in challenger)
    last, first = repository.connection.execute(
        "SELECT max(CASE WHEN role = 'champion' THEN rowid END), "
        "min(CASE WHEN role = 'challenger' THEN rowid END) FROM forecasts"
    ).fetchone()
    assert last < first
    # Dòng `analyze` của champion không bị ghi đè.
    run_id = champion[0].run_id
    steps = [run.step for run in repository.list_runs() if run.run_id == run_id]
    assert steps.count("analyze") == steps.count(f"challenger:{spec}") == 5
    assert shadow.failures() == []


def test_a_broken_challenger_harms_neither_the_champion_nor_the_others(shadow: Shadow) -> None:
    broken = shadow.add("hong", BROKEN, spec="hong01")
    good = shadow.add("tot", GOOD)
    seen: list[StepContext] = []

    def report(context: StepContext) -> StepOutcome:
        seen.append(context)
        return StepOutcome()

    result = shadow.run(post_steps=[PostStep("report", report)])

    repository = shadow.world.repository
    assert result.status == "ok"
    assert len(repository.load_forecasts()) == 10
    assert {f.model_spec_version for f in repository.load_forecasts(role="challenger")} == {good}
    [alert] = shadow.failures()
    assert alert.subject == broken
    assert "khong-co" in alert.message
    [row] = repository.list_runs(step=f"challenger:{broken}")
    assert row.status == "failed"
    [daily] = repository.list_runs(step="daily")
    assert daily.status == "ok"
    [context] = seen
    assert [(c.model_spec_version, c.status) for c in context.challengers] == [
        (broken, "failed"),
        (good, "ok"),
    ]


def test_a_failed_challenger_is_not_retried_by_the_next_run(shadow: Shadow) -> None:
    shadow.add("hong", BROKEN, spec="hong01")
    shadow.run()

    again = shadow.run()

    assert again.action == "exit"
    [alert] = shadow.failures()
    assert alert.occurrences == 1


def test_a_changed_base_config_stops_only_the_challenger_it_affects(shadow: Shadow) -> None:
    shadow.add("lech", OTHER, spec="specdaduyet1")
    good = shadow.add("tot", GOOD)

    shadow.run()

    [alert] = shadow.failures()
    assert alert.subject == "specdaduyet1"
    assert "lệch" in alert.message
    found = shadow.world.repository.load_forecasts(role="challenger")
    assert {f.model_spec_version for f in found} == {good}


def test_the_alert_survives_monitor_and_closes_when_the_challenger_runs_again(
    shadow: Shadow,
) -> None:
    spec = shadow.add("thu", GOOD)
    [candidate] = app_context(shadow.world).challengers()
    shadow.run()  # có giá, chất lượng và dự báo của champion

    def broken() -> Any:
        raise RuntimeError("hỏng tạm thời")

    def attempt(run: ChallengerRun) -> str:
        run_context.start_run()
        [result] = run_challengers(
            [run],
            repository=shadow.world.repository,
            calendar=shadow.world.calendar,
            clock=shadow.world.clock,
            manual=shadow.world.sources().manual,
            symbols=["MBB"],
            session=FRIDAY,
        )
        return result.status

    assert attempt(ChallengerRun(candidate.challenger, broken)) == "failed"
    app_context(shadow.world).monitor()
    assert [alert.subject for alert in shadow.failures()] == [spec]

    assert attempt(candidate) == "ok"
    assert shadow.failures() == []


def test_the_daily_report_does_not_change_when_a_challenger_fails(shadow: Shadow) -> None:
    def report() -> DailyReportData:
        return build_daily_report(
            repository=shadow.world.repository,
            config=shadow.world.config,
            session=FRIDAY,
            generated_at=EVENING,
        )

    shadow.run()
    before = report()
    shadow.add("hong", BROKEN, spec="hong01")
    run_challengers(
        app_context(shadow.world).challengers(),
        repository=shadow.world.repository,
        calendar=shadow.world.calendar,
        clock=shadow.world.clock,
        manual=shadow.world.sources().manual,
        symbols=["MBB"],
        session=FRIDAY,
    )

    assert len(shadow.failures()) == 1
    assert report() == before


def test_closed_challengers_do_not_run(shadow: Shadow) -> None:
    spec = shadow.add("thu", GOOD)
    shadow.world.repository.save_challenger_event(
        ChallengerEvent(
            model_spec_version=spec,
            experiment_id="thu",
            kind="closed",
            actor="vinh",
            at=EVENING,
        )
    )

    assert app_context(shadow.world).challengers() == []
