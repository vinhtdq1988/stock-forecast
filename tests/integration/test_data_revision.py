"""Nguồn sửa giá quá khứ: kết quả đã chấm thành “nghi vấn”, bản cũ còn nguyên (FR-036)."""

from collections.abc import Iterator
from datetime import date
from pathlib import Path

import pandas as pd
import pytest

from stock_analysis.backtest.refit import select_samples
from tests.helpers.backtest_world import BacktestWorld
from tests.helpers.evaluation_world import (
    FORECAST_DAYS,
    build_template,
    copy_world,
    count,
    evaluate,
    revise_close,
)

MIDDLE = FORECAST_DAYS[1]
AFFECTED = {MIDDLE: "ngày dự báo", date(2020, 2, 14): "ngày giữa", date(2020, 2, 19): "ngày đích"}


@pytest.fixture(scope="module")
def template(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return build_template(tmp_path_factory.mktemp("revision") / "template")


@pytest.fixture
def world(template: Path, tmp_path: Path) -> Iterator[BacktestWorld]:
    found = copy_world(template, tmp_path / "world")
    yield found
    found.repository.close()


def h5_forecast(world: BacktestWorld) -> str:
    """Dự báo h5 của AAA ngày 12/02/2020, đáo hạn 19/02/2020."""
    [found] = [
        f for f in world.repository.load_forecasts(symbol="AAA", as_of=MIDDLE) if f.horizon == "h5"
    ]
    return found.forecast_id or ""


@pytest.mark.parametrize("day", list(AFFECTED), ids=list(AFFECTED.values()))
def test_a_scored_outcome_is_replaced_by_a_suspect_one(world: BacktestWorld, day: date) -> None:
    evaluate(world)
    forecast_id = h5_forecast(world)
    [old] = world.repository.load_outcomes(forecast_id=forecast_id)
    assert (old.status, old.target_date) == ("ok", date(2020, 2, 19))
    revise_close(world, "AAA", day, 1.03)

    result = evaluate(world)

    history = world.repository.load_outcomes(forecast_id=forecast_id, history=True)
    assert [item.status for item in history] == ["ok", "suspect"]
    assert history[0] == old
    assert history[1].supersedes == old.outcome_id
    assert day.isoformat() in (history[1].reason or "")
    assert result.superseded > 0
    main = {o.forecast_id for o in world.repository.load_outcomes(scoring_only=True)}
    assert forecast_id not in main
    [alert] = world.repository.list_alerts()
    assert (alert.kind, alert.subject, alert.occurrences) == ("data_revised", "AAA", 1)


def test_running_again_adds_no_row_and_no_alert(world: BacktestWorld) -> None:
    evaluate(world)
    revise_close(world, "AAA", MIDDLE, 1.03)
    evaluate(world)
    before = count(world, "forecast_outcomes")

    again = evaluate(world)

    assert again.superseded == 0
    assert count(world, "forecast_outcomes") == before
    assert [alert.occurrences for alert in world.repository.list_alerts()] == [1]


def test_a_change_within_the_tolerance_replaces_nothing(world: BacktestWorld) -> None:
    evaluate(world)
    before = count(world, "forecast_outcomes")
    revise_close(world, "AAA", MIDDLE, 1.001)

    evaluate(world)

    assert count(world, "forecast_outcomes") == before
    assert world.repository.list_alerts() == []


def test_suspect_outcomes_are_not_used_for_learning(world: BacktestWorld) -> None:
    evaluate(world)
    revise_close(world, "AAA", MIDDLE, 1.03)
    evaluate(world)
    [outcome] = world.repository.load_outcomes(forecast_id=h5_forecast(world))
    labels = pd.DataFrame(
        {
            "symbol": ["AAA", "BBB"],
            "horizon": "h5",
            "as_of_date": MIDDLE,
            "target_date": outcome.target_date,
            "actual": "UP",
            "status": [outcome.status, "ok"],
        }
    )

    found = select_samples(labels, known_until=date(2020, 4, 1), locked=[])

    assert found["symbol"].tolist() == ["BBB"]
