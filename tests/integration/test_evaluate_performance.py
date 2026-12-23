"""Hiệu năng chấm điểm (SC-008): chấm hết dự báo đáo hạn, rồi chạy bước `monitor`, không làm
`sa run daily` vượt 5 phút.

Dữ liệu giả chỉ có 2 mã, nên đo thời gian cho mỗi dự báo rồi quy ra 5 mã, 2 khung, một năm
dự báo tích lũy (khoảng 250 phiên) để so với giới hạn.
"""

import time
from collections.abc import Iterator
from datetime import date, datetime, timedelta
from datetime import time as clock_time
from pathlib import Path

import pandas as pd
import pytest

from stock_analysis.adapters.storage.artifacts import FileArtifactStore
from stock_analysis.core import run_context
from stock_analysis.core.models import ForecastOutcome
from stock_analysis.pipeline.monitor import run_monitor
from stock_analysis.pipeline.reconcile import run_reconcile
from stock_analysis.pipeline.scorecard import run_scorecard
from tests.helpers.analysis_world import app_context
from tests.helpers.backtest_world import BacktestWorld, calendar
from tests.helpers.bars import rising
from tests.helpers.clock import VIETNAM
from tests.helpers.evaluation_world import (
    HORIZONS,
    LAST_DATA_DAY,
    SYMBOLS,
    analyze_day,
    build_template,
    copy_world,
    evaluate,
)
from tests.helpers.pipeline_world import SYMBOLS as SCORED_SYMBOLS
from tests.helpers.pipeline_world import create_world
from tests.helpers.scorecard_rows import scored_rows, stable_forecasts, store_scored
from tests.helpers.scripted_source import backup_source, with_source
from tests.integration.test_scorecard_usecase import add_backtest, add_experiment

LIMIT_SECONDS = 300.0  # SC-008
# Bước `monitor` chỉ đọc tình trạng và ghi vài dòng cảnh báo, nên phải rất nhẹ so với giới hạn.
MONITOR_LIMIT_SECONDS = 30.0
REAL_SYMBOLS, ACCUMULATED_SESSIONS = 5, 250
# Bước `report` cộng scorecard cho 5 mã nhiều năm phải dưới 1 phút (SC-008, F8.02).
REPORT_LIMIT_SECONDS = 60.0
SCORED_SESSIONS, SPEC = 500, "specPERF0001"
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


def test_the_reconcile_step_over_five_symbols_stays_within_the_limit(tmp_path: Path) -> None:
    session = date(2024, 6, 28)
    created, primary = with_source(create_world(tmp_path / "recon"), tmp_path / "files")
    backup = backup_source(created, tmp_path / "backup-files")
    created.clock.set(datetime.combine(session, clock_time(22), VIETNAM))
    for source in (primary, backup):
        source.publish(session)
    try:
        started = time.perf_counter()
        outcome = run_reconcile(
            sources=[primary, backup],
            store=created.store,
            repository=created.repository,
            config=created.config,
            calendar=created.calendar,
            clock=created.clock,
            reports_dir=tmp_path / "reports",
            fetch=True,
        )
        elapsed = time.perf_counter() - started
    finally:
        created.repository.close()

    detail = f"đối chiếu {len(outcome.results)} mã trong {elapsed:.1f}s"
    assert len(outcome.results) == len(SCORED_SYMBOLS), detail
    assert elapsed < LIMIT_SECONDS, detail
    # Số yêu cầu mạng là O(số mã): mỗi nguồn đúng một yêu cầu cho cả 5 mã.
    assert (primary.calls, backup.calls) == (1, 1)


class RealisticWorld:
    """Năm mã × hai khung × 500 phiên đã chấm điểm, kèm một lần backtest để có dải kỳ vọng."""

    def __init__(self, directory: Path) -> None:
        self.world = create_world(directory)
        frames = [
            stable_forecasts(SCORED_SESSIONS, seed=position, symbol=symbol).assign(horizon=horizon)
            for position, symbol in enumerate(SCORED_SYMBOLS)
            for horizon in HORIZONS
        ]
        self.session = frames[0]["as_of_date"].iloc[-1]
        store_scored(self.world.repository, {SPEC: scored_rows(pd.concat(frames), spec=SPEC)})
        add_experiment(self.world)
        add_backtest(self.world, SPEC)


@pytest.fixture
def realistic(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[RealisticWorld]:
    found = RealisticWorld(tmp_path / "realistic")
    bars = rising(1500).reset_index()
    monkeypatch.setattr(found.world.repository, "load_bars", lambda symbol: bars)
    yield found
    found.world.repository.close()


def test_scorecard_and_report_added_to_the_daily_run_stay_within_their_limits(
    realistic: RealisticWorld, tmp_path: Path
) -> None:
    world = realistic.world
    context = app_context(world)
    run_context.start_run()

    started = time.perf_counter()
    scorecard = run_scorecard(
        repository=world.repository,
        artifacts=FileArtifactStore(world.directory / "artifacts"),
        config=world.config,
        clock=world.clock,
        code_version="perf",
    )
    scorecard_seconds = time.perf_counter() - started
    started = time.perf_counter()
    report = context.report(session=realistic.session, reports_dir=tmp_path / "reports")
    report_seconds = time.perf_counter() - started

    detail = (
        f"scorecard {scorecard_seconds:.1f}s, báo cáo {report_seconds:.1f}s "
        f"({len(report.files)} file)"
    )
    assert scorecard.written == {SPEC: "inserted"}, detail
    assert report.errors == {}, detail
    assert len(report.files) >= 2 * (2 + 2 * REAL_SYMBOLS), detail
    assert scorecard_seconds + report_seconds < REPORT_LIMIT_SECONDS, detail
    # Cả pipeline: chấm điểm và monitor đo ở hai test trên đều rất xa giới hạn này.
    assert scorecard_seconds + report_seconds < LIMIT_SECONDS, detail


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
