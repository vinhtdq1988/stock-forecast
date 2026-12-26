"""`run_rerun`: chạy bù một tháng cho kết quả giống chạy đúng ngày, nhưng không là dự báo thật."""

from collections.abc import Iterator
from datetime import date, datetime, time
from pathlib import Path
from typing import Any

import pytest

from stock_analysis.core import run_context
from stock_analysis.core.errors import ConfigError
from stock_analysis.core.models import Forecast
from stock_analysis.pipeline.daily import run_daily
from stock_analysis.pipeline.health import collect_health
from stock_analysis.pipeline.rerun import RerunResult, run_rerun
from stock_analysis.pipeline.steps import PostStep, StepContext, StepOutcome
from tests.helpers.analysis_world import app_context
from tests.helpers.clock import VIETNAM
from tests.helpers.learned import event, state
from tests.helpers.pipeline_world import World, create_world
from tests.helpers.scripted_source import ScriptedSource, with_source

FIRST, LAST = date(2024, 6, 3), date(2024, 6, 28)
LATEST = date(2024, 7, 1)  # thứ Hai: phiên gần nhất lúc chạy bù
SYMBOLS = ["MBB", "VNM"]


def at(day: date, hour: int = 22) -> datetime:
    return datetime.combine(day, time(hour), VIETNAM)


def make_world(root: Path, name: str) -> tuple[World, ScriptedSource]:
    created, source = with_source(create_world(root / name), root / f"{name}-files")
    created.clock.set(at(FIRST))
    return created, source


@pytest.fixture
def worlds(tmp_path: Path) -> Iterator[tuple[tuple[World, ScriptedSource], ...]]:
    """Hai cơ sở dữ liệu độc lập: một chạy đúng ngày, một chạy bù."""
    pair = (make_world(tmp_path, "exact"), make_world(tmp_path, "rerun"))
    yield pair
    for created, _ in pair:
        created.repository.close()


def run_exact(created: World, days: list[date]) -> None:
    """Chạy `run_daily` đúng ngày: đồng hồ ở tối của chính phiên đó."""
    for day in days:
        created.clock.set(at(day))
        run_context.start_run()
        run_daily(
            app_context(created).analysis_setup(),
            source=created.source,
            repository=created.repository,
            sources=created.sources(),
            calendar=created.calendar,
            clock=created.clock,
            reports_dir=created.reports,
            session=day,
            symbols=SYMBOLS,
        )


def rerun(
    created: World, start: date, end: date, *, now: datetime | None = None, **changes: Any
) -> RerunResult:
    created.clock.set(now or at(LATEST))
    arguments: dict[str, Any] = {
        "source": created.source,
        "repository": created.repository,
        "sources": created.sources(),
        "calendar": created.calendar,
        "clock": created.clock,
        "reports_dir": created.reports,
        "start": start,
        "end": end,
        "symbols": SYMBOLS,
    }
    arguments["config"] = created.config
    return run_rerun(app_context(created).champion_setups(), **{**arguments, **changes})


def summary(created: World) -> dict[tuple[str, date, str], tuple[Any, ...]]:
    """Mỗi dự báo: nhãn, điểm tin cậy, input_hash và tín hiệu của nó."""
    found: dict[tuple[str, date, str], tuple[Any, ...]] = {}
    for forecast in created.repository.load_forecasts():
        signals = created.repository.load_signals(signal_ids=list(forecast.signals_ref))
        found[(forecast.symbol, forecast.as_of_date, forecast.horizon)] = (
            forecast.label,
            forecast.confidence,
            forecast.input_hash,
            sorted((s.analyzer_id, s.direction, s.strength, s.confidence) for s in signals),
        )
    return found


def sessions(created: World) -> list[date]:
    return created.calendar.trading_days(FIRST, LAST)


def test_a_month_of_reruns_matches_the_exact_day_runs_but_is_never_live(
    worlds: tuple[tuple[World, ScriptedSource], ...],
) -> None:
    (exact, exact_source), (bumped, bumped_source) = worlds
    days = sessions(exact)
    for day in days:
        exact_source.publish(day)
        bumped_source.publish(day)
    run_exact(exact, days)

    result = rerun(bumped, FIRST, LAST)

    assert [day.session for day in result.days] == days
    assert result.status == "ok"
    expected = summary(exact)
    assert len(expected) == len(days) * len(SYMBOLS) * 2
    assert summary(bumped) == expected
    assert all(f.live_eligible for f in exact.repository.load_forecasts())
    assert not any(f.live_eligible for f in bumped.repository.load_forecasts())
    assert len({day.run_id for day in result.days}) == len(days)


def test_a_rerun_session_still_has_no_live_forecast_in_the_health_report(
    worlds: tuple[tuple[World, ScriptedSource], ...],
) -> None:
    _, (bumped, bumped_source) = worlds
    days = sessions(bumped)
    for day in days:
        bumped_source.publish(day)

    rerun(bumped, FIRST, LAST)

    report = collect_health(
        repository=bumped.repository,
        config=bumped.config,
        calendar=bumped.calendar,
        clock=bumped.clock,
        current_version=app_context(bumped).model_spec_version,
        since=FIRST,
    )
    by_session = {item.session: item for item in report.sessions}
    # Chạy bù không thành dự báo thật: phiên vẫn thiếu dự báo thật cho mọi mã.
    assert all(by_session[day].status == "failed" for day in days)
    assert all(set(by_session[day].missing) >= set(SYMBOLS) for day in days)


def recording_step(name: str, calls: list[StepContext]) -> PostStep:
    def run(context: StepContext) -> StepOutcome:
        calls.append(context)
        return StepOutcome(f"{name} xong")

    return PostStep(name, run)


def test_each_day_gets_a_new_run_and_monitor_runs_only_for_the_latest_session(
    worlds: tuple[tuple[World, ScriptedSource], ...],
) -> None:
    _, (created, source) = worlds
    days = created.calendar.trading_days(date(2024, 6, 26), LAST)
    for day in days:
        source.publish(day)
    calls: list[StepContext] = []
    post = [recording_step("monitor", calls), recording_step("report", calls)]

    # Đồng hồ ở tối phiên cuối: đó là phiên gần nhất.
    result = rerun(created, days[0], LAST, now=at(LAST), post_steps=post)

    assert [day.session for day in result.days] == days
    assert len({day.run_id for day in result.days}) == len(days)
    assert len([c for c in calls if c.session == LAST]) == 2  # monitor và report
    assert [(c.session, c.run_id) for c in calls if c.session != LAST] == [
        (day.session, day.run_id) for day in result.days[:-1]
    ]
    for context in calls:
        assert context.notify is False
        assert context.trigger == "manual"
    rows = created.repository.list_runs(step="monitor")
    assert [row.target_session for row in rows] == [LAST]


def test_learn_never_runs_in_a_rerun_even_when_it_is_the_chosen_step(
    worlds: tuple[tuple[World, ScriptedSource], ...],
) -> None:
    _, (created, source) = worlds
    source.publish(LAST)
    calls: list[StepContext] = []

    result = rerun(
        created,
        LAST,
        LAST,
        now=at(LAST),
        steps=["learn"],
        post_steps=[recording_step("learn", calls)],
    )

    assert calls == []
    [day] = result.days
    assert day.daily is not None
    [skipped] = day.daily.post_steps
    assert skipped.name == "learn"
    assert "chạy bù" in skipped.message


def test_a_rerun_ignores_a_state_approved_after_the_session(
    worlds: tuple[tuple[World, ScriptedSource], ...],
) -> None:
    (exact, exact_source), (bumped, bumped_source) = worlds
    days = exact.calendar.trading_days(date(2024, 6, 27), LAST)
    for created, source in worlds:
        learning = created.config.learning.model_copy(update={"enabled": True})
        created.config = created.config.model_copy(update={"learning": learning})
        for day in days:
            source.publish(day)
    run_exact(exact, days)
    spec = app_context(bumped).model_spec_version
    learned = state("later", model_spec_version=spec)
    # Duyệt vào tối thứ Hai 01/07, sau mọi phiên được chạy bù.
    approved = event("later", "approved", 0).model_copy(update={"at": at(LATEST, 20)})
    bumped.repository.save_learned_state(learned, [event("later", "created", 0), approved])

    rerun(bumped, days[0], LAST)

    assert summary(bumped) == summary(exact)
    assert {f.learned_state_version for f in bumped.repository.load_forecasts()} == {None}


def test_a_rerun_beyond_the_latest_session_is_a_config_error(
    worlds: tuple[tuple[World, ScriptedSource], ...],
) -> None:
    _, (created, _) = worlds

    with pytest.raises(ConfigError, match="phiên gần nhất"):
        rerun(created, FIRST, date(2024, 7, 2))


def test_a_reversed_range_is_a_config_error(
    worlds: tuple[tuple[World, ScriptedSource], ...],
) -> None:
    _, (created, _) = worlds

    with pytest.raises(ConfigError, match="sau"):
        rerun(created, LAST, FIRST)


def test_a_range_without_a_trading_day_is_a_config_error(
    worlds: tuple[tuple[World, ScriptedSource], ...],
) -> None:
    _, (created, _) = worlds

    with pytest.raises(ConfigError, match="không có phiên"):
        rerun(created, date(2024, 6, 29), date(2024, 6, 30))


def test_only_the_selected_steps_run(worlds: tuple[tuple[World, ScriptedSource], ...]) -> None:
    _, (created, source) = worlds
    source.publish(LAST)
    rerun(created, LAST, LAST, steps=["ingest", "quality", "adjust"])
    assert created.repository.load_forecasts() == []

    result = rerun(created, LAST, LAST, steps=["analyze"])

    assert result.status == "ok"
    assert len(created.repository.load_forecasts()) == len(SYMBOLS) * 2
    [only] = result.days
    assert created.repository.list_runs(run_id=only.run_id, step="ingest") == []


def test_a_day_without_its_cafef_file_fails_alone_and_the_range_is_partial(
    worlds: tuple[tuple[World, ScriptedSource], ...],
) -> None:
    _, (created, source) = worlds
    days = created.calendar.trading_days(date(2024, 6, 24), LAST)
    missing = days[2]
    for day in days:
        if day != missing:
            source.publish(day)

    result = rerun(created, days[0], days[-1])

    by_session = {day.session: day for day in result.days}
    assert result.status == "partial"
    assert by_session[missing].status == "waiting"
    assert str(missing) in by_session[missing].reason
    assert all(day.status == "ok" for session, day in by_session.items() if session != missing)
    assert {f.as_of_date for f in created.repository.load_forecasts()} == set(days) - {missing}


def test_a_range_where_every_day_lacks_its_file_fails(
    worlds: tuple[tuple[World, ScriptedSource], ...],
) -> None:
    _, (created, _) = worlds

    result = rerun(created, LAST, LAST)

    assert result.status == "failed"


def test_a_day_that_raises_does_not_stop_the_other_days(
    worlds: tuple[tuple[World, ScriptedSource], ...], monkeypatch: pytest.MonkeyPatch
) -> None:
    _, (created, source) = worlds
    days = created.calendar.trading_days(date(2024, 6, 26), LAST)
    for day in days:
        source.publish(day)
    fetch = source.fetch

    def broken(session: date) -> Any:
        if session == days[1]:
            raise RuntimeError("mất mạng")
        return fetch(session)

    monkeypatch.setattr(source, "fetch", broken)

    result = rerun(created, days[0], days[-1])

    by_session = {day.session: day for day in result.days}
    assert result.status == "partial"
    assert by_session[days[1]].status == "failed"
    assert "RuntimeError: mất mạng" in by_session[days[1]].reason
    assert by_session[days[0]].status == by_session[days[2]].status == "ok"


def test_a_rerun_forecast_carries_the_data_cutoff_of_its_session(
    worlds: tuple[tuple[World, ScriptedSource], ...],
) -> None:
    _, (created, source) = worlds
    source.publish(LAST)

    rerun(created, LAST, LAST)

    forecasts: list[Forecast] = created.repository.load_forecasts()
    assert forecasts
    assert {f.as_of_date for f in forecasts} == {LAST}
    assert all(f.data_cutoff <= LAST for f in forecasts)
