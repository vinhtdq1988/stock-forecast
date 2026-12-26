"""Safe mode: bật khi có bất thường, áp dụng từ phiên kế tiếp, chỉ người mới thoát (FR-037)."""

from collections.abc import Iterator
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import pytest

from stock_analysis.core.bar_merge import merge_bars
from stock_analysis.core.errors import ConfigError
from stock_analysis.core.learned import DriftReference, StateEvent, state_statuses
from stock_analysis.core.models import Forecast
from stock_analysis.pipeline import drift as module
from stock_analysis.pipeline.analyze import run_analyze
from stock_analysis.pipeline.safe_mode import resume
from tests.helpers.backtest_world import BacktestWorld
from tests.helpers.learned import state
from tests.helpers.learning_world import (
    REFITS,
    SESSIONS,
    after,
    analyze,
    evening,
    learn,
    learning_world,
)

DAY = REFITS[1]


@pytest.fixture
def world(tmp_path: Path) -> Iterator[BacktestWorld]:
    found = learning_world(tmp_path / "world")
    yield found
    found.repository.close()


def approve(world: BacktestWorld, name: str, hours_before: int) -> None:
    """Lưu một trạng thái đã duyệt trước tối ngày `DAY`."""
    at = evening(DAY) - timedelta(hours=hours_before)
    world.repository.save_learned_state(
        state(
            name,
            model_spec_version=world.context().model_spec_version,
            cutoff=date(2020, 2, 3),
            created_at=at,
        ),
        [
            StateEvent(state_id=name, kind="created", actor="system", at=at),
            StateEvent(state_id=name, kind="approved", actor="vinh", at=at),
        ],
    )


def revise(world: BacktestWorld, seen: date, *, symbol: str = "AAA", factor: float = 1.03) -> None:
    """Nguồn sửa giá của phiên đầu tháng 2/2020; hệ thống thấy vào tối ngày `seen`."""
    stored = world.repository.load_bars(symbol)
    row = stored[stored["date"] == pd.Timestamp(2020, 2, 3)].copy()
    for column in ("open", "high", "low", "close"):
        row[column] = row[column] * factor
    row["ingested_at"] = pd.Timestamp(evening(seen))
    world.repository.save_symbol_prices(symbol, merge_bars(stored, row), None)


def check(world: BacktestWorld, day: date) -> Any:
    world.clock.set(evening(day))
    return world.context().drift(session=day)


def flags(forecasts: list[Forecast]) -> set[tuple[bool, str | None]]:
    return {(f.safe_mode, f.learned_state_version) for f in forecasts}


def test_safe_mode_starts_next_session_with_the_previous_state(world: BacktestWorld) -> None:
    approve(world, "first", 20)
    approve(world, "second", 10)
    revise(world, DAY)

    check(world, DAY)

    [event] = world.repository.load_safe_mode_events()
    assert (event.kind, event.effective_from) == ("enter", after(DAY))
    assert flags(analyze(world, DAY)) == {(False, "second")}
    made = analyze(world, after(DAY))
    assert flags(made) == {(True, "first")}
    assert all(f.uncertain for f in made)


@pytest.mark.parametrize("fallback", ["previous_state", "equal_weights"])
def test_without_an_older_state_the_initial_weights_are_used(
    world: BacktestWorld, fallback: str
) -> None:
    if fallback == "equal_weights":
        approve(world, "first", 20)
    approve(world, "second", 10)
    world.reload(monitoring={"safe_mode": {"enabled": True, "fallback": fallback}})
    revise(world, DAY)
    check(world, DAY)

    made = analyze(world, after(DAY))

    assert flags(made) == {(True, None)}
    assert not any(f.calibrated for f in made)


@pytest.mark.parametrize("fallback", ["previous_state", "equal_weights"])
def test_a_meta_model_without_a_spare_state_votes_instead_of_going_silent(
    world: BacktestWorld, fallback: str
) -> None:
    world.reload(
        aggregator={"id": "meta_model", "params": {}},
        monitoring={"safe_mode": {"enabled": True, "fallback": fallback}},
    )
    approve(world, "only", 10)
    revise(world, DAY)
    check(world, DAY)

    made = analyze(world, after(DAY))

    assert flags(made) == {(True, None)}
    assert {f.aggregator_id for f in made} == {"weighted_vote"}
    assert all(f.uncertain for f in made)


def test_outside_safe_mode_a_meta_model_without_a_model_stays_silent(
    world: BacktestWorld,
) -> None:
    world.reload(aggregator={"id": "meta_model", "params": {}})

    with pytest.raises(AssertionError, match="chưa có bản nào được duyệt"):
        analyze(world, DAY)

    runs = [run for run in world.repository.list_runs(step="analyze") if run.target_session == DAY]
    assert {run.status for run in runs} == {"skipped"}
    assert all("chưa có bản nào được duyệt" in (run.message or "") for run in runs)


def test_a_backfill_of_an_earlier_day_is_not_flagged(world: BacktestWorld) -> None:
    approve(world, "first", 20)
    revise(world, DAY)
    check(world, DAY)
    world.clock.set(evening(after(DAY, 3)))
    context = world.context()

    result = run_analyze(
        context.analysis_setup(),
        repository=context.repository,
        calendar=context.calendar,
        clock=context.clock,
        manual=context.manual_actions(),
        as_of=DAY,
    )

    assert flags([f for item in result.symbols for f in item.forecasts]) == {(False, "first")}


def test_it_stays_on_until_someone_resumes_it(world: BacktestWorld) -> None:
    revise(world, DAY)
    check(world, DAY)
    for number in range(1, 9):  # nhiều phiên yên ổn, lần sửa giá đã ra khỏi khoảng xét
        check(world, after(DAY, number))
    last = after(DAY, 9)
    assert {f.safe_mode for f in analyze(world, last)} == {True}

    resume(world.repository, actor="vinh", reason="đã đối chiếu", now=evening(last))

    event = world.repository.load_safe_mode_events()[-1]
    assert (event.kind, event.actor, event.reason) == ("exit", "vinh", "đã đối chiếu")
    assert {f.safe_mode for f in analyze(world, after(last))} == {False}
    with pytest.raises(ConfigError, match="safe mode"):
        resume(world.repository, actor="vinh", reason="x", now=evening(last))


def test_the_same_event_does_not_switch_it_on_again_but_a_new_one_does(
    world: BacktestWorld,
) -> None:
    revise(world, DAY)
    check(world, DAY)
    resume(world.repository, actor="vinh", reason="đã xem", now=evening(DAY))

    check(world, after(DAY))
    assert world.repository.load_safe_mode_events()[-1].kind == "exit"

    revise(world, after(DAY, 2), symbol="BBB")
    check(world, after(DAY, 2))
    assert world.repository.load_safe_mode_events()[-1].kind == "enter"


def test_switched_off_safe_mode_still_raises_the_alert(world: BacktestWorld) -> None:
    world.reload(monitoring={"safe_mode": {"enabled": False}})
    revise(world, DAY)

    check(world, DAY)
    check(world, DAY)

    assert world.repository.load_safe_mode_events() == []
    [alert] = world.repository.list_alerts()
    assert (alert.kind, alert.subject, alert.occurrences) == ("data_revised", "AAA", 1)


@pytest.mark.parametrize("abnormal", [False, True])
def test_lasting_drift_needs_an_abnormal_forecast(
    world: BacktestWorld, monkeypatch: pytest.MonkeyPatch, abnormal: bool
) -> None:
    """Số đo drift luôn vượt (ngưỡng âm); số đo dự báo chỉ vượt khi `abnormal`."""
    world.reload(monitoring={"drift": {"consecutive_sessions": 3}})
    world.repository.save_drift_reference(
        DriftReference(
            model_spec_version=world.context().model_spec_version,
            date_from=date(2019, 1, 2),
            date_to=date(2020, 2, 28),
            payload={
                "metrics": {
                    "feature:ret_1": {"edges": [0.0], "shares": [0.5, 0.5], "limit": -1.0},
                    "forecast:h5": {
                        "edges": None,
                        "shares": [0.4, 0.2, 0.4],
                        "limit": -1.0 if abnormal else 99.0,
                    },
                }
            },
            created_at=evening(DAY),
        )
    )
    days = SESSIONS[:30]
    monkeypatch.setattr(
        module,
        "observe",
        lambda *args, **kwargs: {
            "feature:ret_1": pd.DataFrame({"day": days, "value": np.linspace(-1, 1, 30)}),
            "forecast:h5": pd.DataFrame({"day": days, "value": [0] * 30}),
        },
    )

    for number in range(3):
        assert world.repository.load_safe_mode_events() == []
        check(world, after(DAY, number))

    events = world.repository.load_safe_mode_events()
    assert [event.kind for event in events] == (["enter"] if abnormal else [])
    alerts = {(a.kind, a.subject) for a in run_monitor_step(world, after(DAY, 2))}
    assert ("drift", "feature:ret_1") in alerts
    assert (("safe_mode", "safe_mode") in alerts) == abnormal


def run_monitor_step(world: BacktestWorld, day: date) -> Any:
    world.clock.set(evening(day))
    world.context().monitor()
    return world.repository.list_alerts()


def test_the_alert_closes_after_resuming(world: BacktestWorld) -> None:
    revise(world, DAY)
    check(world, DAY)
    kinds = {alert.kind for alert in run_monitor_step(world, DAY)}
    assert {"data_revised", "safe_mode"} <= kinds

    resume(world.repository, actor="vinh", reason="đã xem", now=evening(DAY))

    kinds = {alert.kind for alert in run_monitor_step(world, after(DAY))}
    assert "safe_mode" not in kinds
    assert "data_revised" in kinds  # chờ người đóng


def test_learning_goes_on_but_never_applies_itself(tmp_path: Path) -> None:
    world = learning_world(tmp_path / "auto", auto_apply=True)
    revise(world, DAY)
    check(world, DAY)  # bật tối nay, áp dụng từ phiên sau: tối nay cũng không được tự áp dụng

    result = learn(world, DAY)

    assert result.outcome == "candidate"
    assert set(state_statuses(world.repository.load_state_events()).values()) == {"pending"}
    world.repository.close()
