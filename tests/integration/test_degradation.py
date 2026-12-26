"""Giám sát suy giảm hằng ngày trên cơ sở dữ liệu thật (FR-018)."""

import uuid
from collections.abc import Iterator
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import pandas as pd
import pytest

from stock_analysis.adapters.storage.artifacts import FileArtifactStore
from stock_analysis.config.schema import AppConfig, SequentialConfig
from stock_analysis.core.models import Alert, AlertKind
from stock_analysis.pipeline.degradation import (
    DegradationResult,
    calibrate_degradation,
    daily_differences,
    run_degradation,
)
from stock_analysis.pipeline.scorecard import LEARNED_KEY
from stock_analysis.pipeline.steps import StepContext
from tests.helpers.analysis_world import app_context
from tests.helpers.degradation_world import (
    BRIER_BASELINE,
    BRIER_RIGHT,
    BRIER_WRONG,
    SPEC,
    evening,
    frame,
    save_backtest,
    session_of,
    store_reference,
)
from tests.helpers.pipeline_world import World, create_world
from tests.helpers.scorecard_rows import scored_rows, stable_forecasts, store_scored

SUBJECT = f"{SPEC}:h5"


@pytest.fixture
def world(tmp_path: Path) -> Iterator[World]:
    created = create_world(tmp_path / "world")
    yield created
    created.repository.close()


def store(world: World, pattern: str, *, reference: bool = True) -> None:
    store_scored(world.repository, {SPEC: scored_rows(frame(pattern), spec=SPEC)})
    if reference:
        store_reference(world.repository)


def degrade(world: World, session: date, config: AppConfig | None = None) -> DegradationResult:
    world.clock.set(evening(session))
    return run_degradation(
        repository=world.repository,
        config=config or world.config,
        calendar=world.calendar,
        clock=world.clock,
        session=session,
        current_version=SPEC,
    )


def run(world: World, session: date) -> None:
    """Một phiên: đo suy giảm rồi chạy `monitor`, như bước phụ hằng ngày."""
    degrade(world, session)
    app_context(world).monitor(current_version=SPEC)


def alerts(world: World, kind: AlertKind) -> list[Alert]:
    return [item for item in world.repository.list_alerts() if item.kind == kind]


def test_the_series_is_the_daily_mean_of_the_brier_difference() -> None:
    table = pd.concat([frame("RW"), frame("WW", symbol="BBB")], ignore_index=True)

    found = daily_differences(table, "random")

    right, wrong = BRIER_RIGHT - BRIER_BASELINE, BRIER_WRONG - BRIER_BASELINE
    assert found.tolist() == pytest.approx([(right + wrong) / 2, wrong])
    assert list(found.index) == sorted(set(table["as_of_date"]))


def test_half_the_limit_warns_and_the_full_limit_alerts(world: World) -> None:
    store(world, "RWRWWW")

    run(world, session_of(3))  # một phiên sai: CUSUM = 1
    assert alerts(world, "degradation_warn") == alerts(world, "degradation") == []

    run(world, session_of(4))  # CUSUM = 2, quá nửa ngưỡng
    [warning] = alerts(world, "degradation_warn")
    assert warning.subject == SUBJECT
    assert alerts(world, "degradation") == []

    run(world, session_of(6))  # CUSUM = 4, quá ngưỡng
    [alert] = alerts(world, "degradation")
    assert alert.subject == SUBJECT
    assert "random" in alert.message
    assert "sa alerts ack" in alert.message


def test_only_results_known_at_the_session_are_used(world: World) -> None:
    store(world, "WWWW")

    assert degrade(world, session_of(2)).measures["h5"].value == pytest.approx(2)
    assert degrade(world, session_of(4)).measures["h5"].value == pytest.approx(4)


def test_running_a_session_again_gives_the_same_number(world: World) -> None:
    store(world, "WWW")

    first, second = degrade(world, session_of(3)), degrade(world, session_of(3))

    assert first.measures == second.measures


def test_the_alert_stays_open_until_a_person_closes_it(world: World) -> None:
    store(world, "WWWW" + "R" * 6)
    run(world, session_of(4))

    run(world, session_of(10))

    assert len(alerts(world, "degradation")) == 1


def test_after_an_ack_the_series_starts_again_from_the_next_session(world: World) -> None:
    store(world, "WWWWW" + "RW" + "WWW")
    run(world, session_of(4))
    [alert] = alerts(world, "degradation")
    assert alert.alert_id is not None
    world.clock.advance(timedelta(minutes=5))
    world.repository.acknowledge(alert.alert_id, at=world.clock.now())

    app_context(world).monitor(current_version=SPEC)  # cùng buổi tối: không mở lại
    assert alerts(world, "degradation") == []

    found = degrade(world, session_of(5)).measures["h5"]
    assert (found.sessions, found.value) == (1, pytest.approx(1))
    run(world, session_of(7))
    assert alerts(world, "degradation") == []
    run(world, session_of(10))
    assert len(alerts(world, "degradation")) == 1


def test_without_a_limit_it_only_says_so(world: World) -> None:
    store(world, "WWWWWW", reference=False)

    found = degrade(world, session_of(6))
    app_context(world).monitor(current_version=SPEC)

    assert found.measures == {}
    assert "sa monitor calibrate" in found.summary
    assert alerts(world, "degradation") == alerts(world, "degradation_warn") == []


def test_a_horizon_without_a_limit_is_named(world: World) -> None:
    store(world, "WW")

    found = degrade(world, session_of(2))

    assert found.uncalibrated == ("h20",)
    assert "h20" in found.summary


def test_turned_off_it_measures_nothing(world: World) -> None:
    store(world, "WWWWWW")
    config = with_sequential(world.config, enabled=False)

    found = degrade(world, session_of(6), config)

    assert found.measures == {}
    assert world.repository.load_monitor_events("sequential") == []


def with_sequential(config: AppConfig, *, learning: bool = False, **changes: Any) -> AppConfig:
    monitoring = config.monitoring.model_copy(update={"sequential": SequentialConfig(**changes)})
    learned = config.learning.model_copy(update={"enabled": learning})
    return config.model_copy(update={"monitoring": monitoring, "learning": learned})


@pytest.mark.parametrize(
    ("trigger", "learning", "expected"), [(False, True, 0), (True, False, 0), (True, True, 1)]
)
def test_safe_mode_needs_the_option_and_learning(
    world: World, trigger: bool, learning: bool, expected: int
) -> None:
    store(world, "WWWWW")
    config = with_sequential(world.config, learning=learning, trigger_safe_mode=trigger)

    degrade(world, session_of(4), config)
    degrade(world, session_of(5), config)  # vẫn vượt ngưỡng: không bật lần thứ hai

    events = world.repository.load_safe_mode_events()
    assert len(events) == expected
    if events:
        assert events[0].kind == "enter"
        assert events[0].effective_from == world.calendar.next_trading_day(session_of(4))


def test_calibration_picks_the_best_baseline_and_keeps_its_period(world: World) -> None:
    artifacts = FileArtifactStore(world.directory / "artifacts")
    table = stable_forecasts(300, seed=3)
    run_id = save_backtest(world.repository, artifacts, table, spec=SPEC)
    config = with_sequential(world.config, arl0_sessions=50)

    found = calibrate_degradation(
        config, repository=world.repository, artifacts=artifacts, spec=SPEC
    )

    assert found is not None
    assert found["backtest_run_id"] == run_id
    assert set(found["horizons"]) == {"h5"}  # backtest mẫu không có h20
    item = found["horizons"]["h5"]
    # `random` ghi (0,25; 0,5; 0,25) nên có Brier thấp nhất trong các baseline của dữ liệu mẫu.
    assert item["baseline"] == "random"
    assert item["date_from"] == str(table["as_of_date"].min())
    assert item["date_to"] == str(table["as_of_date"].max())
    assert item["reference"]["target"] == 100  # hai khung, mỗi khung gấp đôi
    assert item["reference"]["mean"] == pytest.approx(daily_differences(table, "random").mean())


def test_calibration_uses_the_forecasts_the_model_learned_to_make(world: World) -> None:
    artifacts = FileArtifactStore(world.directory / "artifacts")
    voted, learned = stable_forecasts(300, seed=3), stable_forecasts(300, seed=4)
    config = with_sequential(world.config, arl0_sessions=50)
    save_backtest(world.repository, artifacts, voted, spec=SPEC, learned=learned)
    # Lần chạy sau không kèm phần tự học (ví dụ độ nhạy) nên không được chọn.
    save_backtest(world.repository, artifacts, voted, spec=SPEC, metrics={LEARNED_KEY: False})

    found = calibrate_degradation(
        config, repository=world.repository, artifacts=artifacts, spec=SPEC
    )

    assert found is not None
    mean = found["horizons"]["h5"]["reference"]["mean"]
    assert mean == pytest.approx(daily_differences(learned, "random").mean())
    assert mean != pytest.approx(daily_differences(voted, "random").mean())


def test_without_a_backtest_there_is_no_calibration(world: World) -> None:
    artifacts = FileArtifactStore(world.directory / "artifacts")

    assert (
        calibrate_degradation(
            world.config, repository=world.repository, artifacts=artifacts, spec=SPEC
        )
        is None
    )


def test_a_failing_degradation_check_does_not_stop_the_monitor(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[str] = []

    class Done:
        summary = "xong"

    def broken(**_: Any) -> None:
        calls.append("degradation")
        raise RuntimeError("suy giảm hỏng giả")

    def fine(name: str) -> Any:
        def call(**_: Any) -> Done:
            calls.append(name)
            return Done()

        return call

    monkeypatch.setattr("stock_analysis.cli.composition.run_degradation", broken)
    for name in ("drift", "monitor", "scorecard"):
        monkeypatch.setattr(f"stock_analysis.cli.composition.run_{name}", fine(name))
    [step] = [item for item in app_context(world).post_steps() if item.name == "monitor"]

    with pytest.raises(RuntimeError, match="suy giảm hỏng giả"):
        step.run(StepContext(date(2026, 12, 18), str(uuid.uuid4()), "manual", True, ()))

    assert calls == ["drift", "degradation", "monitor", "scorecard"]
