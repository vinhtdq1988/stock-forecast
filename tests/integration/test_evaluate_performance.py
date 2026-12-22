"""Hiệu năng chấm điểm (SC-008): chấm hết dự báo đáo hạn, rồi chạy bước `monitor`, không làm
`sa run daily` vượt 5 phút.

Dữ liệu giả chỉ có 2 mã, nên đo thời gian cho mỗi dự báo rồi quy ra 5 mã, 2 khung, một năm
dự báo tích lũy (khoảng 250 phiên) để so với giới hạn.
"""

import time
from collections.abc import Iterator
from datetime import date, timedelta
from pathlib import Path

import pytest

from stock_analysis.core import run_context
from stock_analysis.core.models import ForecastOutcome
from stock_analysis.pipeline.monitor import run_monitor
from tests.helpers.backtest_world import BacktestWorld, calendar
from tests.helpers.evaluation_world import (
    HORIZONS,
    LAST_DATA_DAY,
    SYMBOLS,
    analyze_day,
    build_template,
    copy_world,
    evaluate,
)

LIMIT_SECONDS = 300.0  # SC-008
# Bước `monitor` chỉ đọc tình trạng và ghi vài dòng cảnh báo, nên phải rất nhẹ so với giới hạn.
MONITOR_LIMIT_SECONDS = 30.0
REAL_SYMBOLS, ACCUMULATED_SESSIONS = 5, 250
# Các phiên thêm vào để có nhiều dự báo đáo hạn cùng lúc; cả h5 và h20 đều đã đáo hạn.
EXTRA_FIRST, EXTRA_LAST = date(2020, 3, 2), date(2020, 3, 27)


@pytest.fixture(scope="module")
def template(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return build_template(tmp_path_factory.mktemp("perf") / "template")


@pytest.fixture
def world(template: Path, tmp_path: Path) -> Iterator[BacktestWorld]:
    found = copy_world(template, tmp_path / "world")
    yield found
    found.repository.close()


def extra_days() -> list[date]:
    days: list[date] = []
    day = EXTRA_FIRST
    while day <= EXTRA_LAST:
        if calendar().is_trading_day(day):
            days.append(day)
        day += timedelta(days=1)
    return days


def test_the_first_run_over_accumulated_forecasts_stays_within_the_limit(
    world: BacktestWorld,
) -> None:
    days = extra_days()
    for day in days:
        analyze_day(world, day)
    forecasts = len(world.repository.load_forecasts())
    assert forecasts >= len(days) * len(SYMBOLS) * len(HORIZONS)

    started = time.perf_counter()
    result = evaluate(world, data_day=LAST_DATA_DAY)
    first_run = time.perf_counter() - started

    # Phiên 28/04 chưa đáo hạn khung nào; mọi dự báo còn lại đều đã được chấm.
    pending = len(SYMBOLS) * len(HORIZONS)
    assert result.scored == forecasts - pending
    assert result.pending == pending
    per_forecast = first_run / result.scored
    real_forecasts = REAL_SYMBOLS * len(HORIZONS) * ACCUMULATED_SESSIONS
    projected = per_forecast * real_forecasts
    detail = (
        f"chấm {result.scored} dự báo trong {first_run:.1f}s "
        f"({per_forecast * 1000:.0f} ms/dự báo), "
        f"quy ra {projected:.0f}s cho {real_forecasts} dự báo"
    )
    assert first_run < LIMIT_SECONDS, detail
    assert projected < LIMIT_SECONDS, detail


class IdleDisk:
    """`DiskProbe` giả: đĩa còn trống, nên bước `monitor` không có gì để báo."""

    def used_percent(self) -> float:
        return 10.0


def test_the_monitor_step_added_after_scoring_keeps_the_daily_run_within_the_limit(
    world: BacktestWorld,
) -> None:
    for day in extra_days():
        analyze_day(world, day)

    started = time.perf_counter()
    evaluate(world, data_day=LAST_DATA_DAY)
    scored_in = time.perf_counter() - started
    run_context.start_run()
    monitor_started = time.perf_counter()
    result = run_monitor(
        repository=world.repository,
        config=world.config,
        calendar=calendar(),
        clock=world.clock,
        disk=IdleDisk(),
        current_version="perf",
    )
    monitor_seconds = time.perf_counter() - monitor_started

    detail = (
        f"chấm điểm {scored_in:.1f}s, monitor {monitor_seconds:.2f}s "
        f"({len(result.conditions)} tình huống)"
    )
    assert monitor_seconds < MONITOR_LIMIT_SECONDS, detail
    assert scored_in + monitor_seconds < LIMIT_SECONDS, detail


def test_the_daily_run_after_the_first_one_scores_nothing_twice_and_is_fast(
    world: BacktestWorld,
) -> None:
    evaluate(world, data_day=LAST_DATA_DAY)

    started = time.perf_counter()
    again = evaluate(world, data_day=LAST_DATA_DAY)
    second_run = time.perf_counter() - started

    assert again.scored == 0
    assert second_run < LIMIT_SECONDS
    outcomes: list[ForecastOutcome] = world.repository.load_outcomes(history=True)
    assert len({o.forecast_id for o in outcomes}) == len(outcomes)
