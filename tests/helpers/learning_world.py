"""Cơ sở dữ liệu giả có bật tự học: hai mã, hai tháng dữ liệu phát triển, hai tháng còn khóa."""

from datetime import date, datetime, time
from pathlib import Path
from typing import Any

from stock_analysis.backtest.training import TrainingSchedule
from stock_analysis.core.models import Forecast
from stock_analysis.pipeline.analyze import run_analyze
from tests.helpers.backtest_world import (
    FIRST_SESSION,
    LAST_SESSION,
    BacktestWorld,
    calendar,
    create_backtest_world,
)
from tests.helpers.clock import VIETNAM

SESSIONS = calendar().trading_days(FIRST_SESSION, LAST_SESSION)
EVERY = 5
# Các mức được hạ để hai tháng dữ liệu đủ học; biên độ rộng nên ứng viên luôn đạt.
LEARNING: dict[str, Any] = {
    "enabled": True,
    "refit_every": EVERY,
    "min_samples": 5,
    "min_effective_samples": 1,
    "noninferiority_window": 2,
    "noninferiority_margin": 2.0,
    "calibration": {"method": "bias_temperature", "min_samples": 100_000},
}


def refit_days(start: date) -> list[date]:
    """Các mốc học từ `start` trở đi."""
    schedule = TrainingSchedule(SESSIONS, anchor=date(2020, 1, 1), refit_every=EVERY)
    return [
        day
        for number, day in enumerate(SESSIONS)
        if day >= start and schedule.refit_position(day) == number
    ]


REFITS = refit_days(date(2020, 3, 1))


def after(day: date, count: int = 1) -> date:
    """Phiên thứ `count` sau `day`."""
    return SESSIONS[SESSIONS.index(day) + count]


def evening(day: date) -> datetime:
    return datetime.combine(day, time(22), VIETNAM)


def learning_world(directory: Path, **changes: Any) -> BacktestWorld:
    world = create_backtest_world(directory)
    world.reload(learning={**LEARNING, **changes})
    return world


def analyze(world: BacktestWorld, day: date) -> list[Forecast]:
    """Dự báo của `day`, tạo vào tối ngày đó."""
    world.clock.set(evening(day))
    context = world.context()
    result = run_analyze(
        context.analysis_setup(),
        repository=context.repository,
        calendar=context.calendar,
        clock=context.clock,
        manual=context.manual_actions(),
        as_of=day,
    )
    found = [forecast for item in result.symbols for forecast in item.forecasts]
    assert found, [item.skip_reasons or item.error for item in result.symbols]
    return found


def learn(world: BacktestWorld, day: date, **changes: Any) -> Any:
    """Bước `learn` vào tối ngày `day`."""
    world.clock.set(evening(day))
    return world.context().learn(session=day, **changes)
