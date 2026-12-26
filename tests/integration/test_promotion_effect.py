"""Sau một promotion: phiên hiệu lực, thí nghiệm và dự báo cũ (spec 003, US1, tiêu chí 5)."""

from collections.abc import Callable, Iterator
from datetime import date, datetime
from pathlib import Path

import pytest
from typer.testing import CliRunner

from stock_analysis.cli.app import app
from stock_analysis.core.challenger import open_challengers
from tests.helpers.backtest_world import BacktestWorld, create_backtest_world
from tests.helpers.clock import VIETNAM, FakeClock
from tests.helpers.promotion_world import EXPERIMENT, OVERLAY, fill_ready
from tests.helpers.report_world import forecast

FRIDAY, MONDAY, TUESDAY = date(2026, 12, 18), date(2026, 12, 21), date(2026, 12, 22)


@pytest.fixture
def world(tmp_path: Path) -> Iterator[BacktestWorld]:
    found = create_backtest_world(tmp_path / "world")
    context = found.context()
    fill_ready(
        found.repository,
        champion=context.model_spec_version,
        spec=context.with_overlay(OVERLAY).model_spec_version,
    )
    yield found
    found.repository.close()


def promote(world: BacktestWorld) -> None:
    [saved] = world.repository.load_challengers()
    result = CliRunner().invoke(
        app,
        [
            *("promote", "--spec", saved.model_spec_version, "--confirm", "--note", "tốt hơn"),
            *("--by", "vinh", "--config", str(world.config_file)),
        ],
    )
    assert result.exit_code == 0, result.output


@pytest.mark.parametrize(
    ("now", "effective"),
    [
        (datetime(2026, 12, 20, 10, tzinfo=VIETNAM), MONDAY),
        (datetime(2026, 12, 21, 9, tzinfo=VIETNAM), MONDAY),
        # Phiên thứ Hai đã tới lượt chạy nhưng chưa có dự báo nào: vẫn thuộc champion cũ.
        (datetime(2026, 12, 21, 23, 30, tzinfo=VIETNAM), TUESDAY),
    ],
)
def test_it_takes_effect_from_the_session_after_the_one_in_turn(
    world: BacktestWorld,
    fixed_clock: Callable[[datetime], None],
    now: datetime,
    effective: date,
) -> None:
    fixed_clock(now)

    promote(world)

    [saved] = world.repository.load_promotions()
    assert saved.effective_from == effective
    world.clock = FakeClock(now)
    context = world.context()
    assert context.champion(effective).model_spec_version == saved.new_spec
    before = world.context().calendar.previous_trading_day(effective)
    assert context.champion(before).model_spec_version == saved.old_spec


def test_a_session_that_already_has_a_forecast_keeps_its_champion(
    world: BacktestWorld, fixed_clock: Callable[[datetime], None]
) -> None:
    fixed_clock(datetime(2026, 12, 21, 9, tzinfo=VIETNAM))
    spec = world.context().model_spec_version
    world.repository.save_forecasts(
        "00000000-0000-4000-8000-000000000001", [], [forecast("MBB", MONDAY, "h5", "UP", spec=spec)]
    )

    promote(world)

    assert world.repository.load_promotions()[0].effective_from == TUESDAY


def test_the_experiment_keeps_the_decision_and_old_forecasts_do_not_change(
    world: BacktestWorld, fixed_clock: Callable[[datetime], None]
) -> None:
    now = datetime(2026, 12, 20, 10, tzinfo=VIETNAM)
    fixed_clock(now)
    query = "SELECT * FROM forecasts ORDER BY rowid"
    before = [tuple(row) for row in world.repository.connection.execute(query)]

    promote(world)

    assert [tuple(row) for row in world.repository.connection.execute(query)] == before
    [saved] = world.repository.load_promotions()
    assert (saved.at, saved.overlay) == (now, OVERLAY)
    assert [item.passed for item in saved.conditions] == [True] * 4
    experiment = world.repository.get_experiment(EXPERIMENT)
    assert experiment is not None
    assert (experiment.status, experiment.decision) == ("closed", "accepted")
    result = experiment.result or ""
    for part in ("vinh", "2026-12-20", MONDAY.isoformat(), *(c.name for c in saved.conditions)):
        assert part in result
    repository = world.repository
    events = repository.load_challenger_events()
    assert open_challengers(repository.load_challengers(), events) == []
    assert events[-1].kind == "promoted"
