"""Nạp dữ liệu bổ sung và dùng nó khi phân tích (spec 003, US4, tiêu chí 2, 4 và 5)."""

import json
from collections.abc import Iterator
from dataclasses import replace
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import pandas as pd
import pytest

from stock_analysis.backtest.engine import engine_settings, run_signals, with_extra
from stock_analysis.backtest.holdout import SymbolData, cut_data
from stock_analysis.backtest.windows import EvaluationWindow
from stock_analysis.cli.composition import forecast_model_factory
from stock_analysis.config.schema import ExtraDataConfig
from stock_analysis.core import run_context
from stock_analysis.core.extra_data import ExtraBatch, ExtraData, QuarterReport
from stock_analysis.core.models import Instrument
from stock_analysis.core.ports import ExtraDataSource
from stock_analysis.pipeline.analyze import AnalyzeResult, run_analyze
from stock_analysis.pipeline.daily import run_daily
from stock_analysis.pipeline.extra_data import ExtraDataResult, load_extra, run_extra_data
from tests.helpers.analysis_world import app_context, build_template, copy_world
from tests.helpers.extra_data import SampleSource, reports
from tests.helpers.pipeline_world import SYMBOLS, World

AS_OF = date(2024, 6, 28)
ON = ExtraDataConfig(enabled=True, source="sample")
ROW = {
    "symbol": "MBB",
    "quarter": "2023Q4",
    "published": "2024-01-30",
    "net_profit": 10,
    "equity": 100,
}
OVERLAY = {
    "analyzers": [
        {"id": "trend", "enabled": True, "weight": 1.0},
        {"id": "momentum", "enabled": True, "weight": 1.0},
        {"id": "fundamental", "enabled": True, "weight": 1.0},
    ]
}


@pytest.fixture(scope="module")
def template(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return build_template(tmp_path_factory.mktemp("extra"))


@pytest.fixture
def world(template: Path, tmp_path: Path) -> Iterator[World]:
    found = copy_world(template, tmp_path / "world")
    yield found
    found.repository.close()


def load(
    world: World, source: ExtraDataSource | None, settings: ExtraDataConfig = ON
) -> ExtraDataResult:
    return run_extra_data(
        settings,
        build=lambda: source,
        repository=world.repository,
        clock=world.clock,
        symbols=SYMBOLS,
        session=AS_OF,
    )


def alerts(world: World) -> list[str]:
    return [a.message for a in world.repository.list_alerts() if a.kind == "extra_data_missing"]


def sample(*rows: dict[str, Any]) -> SampleSource:
    return SampleSource(json.dumps({"quarters": rows}))


def analyze(world: World, overlay: dict[str, Any] | None = None) -> AnalyzeResult:
    run_context.start_run()
    context = app_context(world)
    setup = (context if overlay is None else context.with_overlay(overlay)).analysis_setup()
    return run_analyze(
        setup,
        repository=world.repository,
        calendar=world.calendar,
        clock=world.clock,
        manual=world.sources().manual,
        as_of=AS_OF,
    )


def test_it_is_off_by_default_and_never_calls_the_source(world: World) -> None:
    source = sample(ROW)

    result = load(world, source, ExtraDataConfig())

    assert (result.status, source.calls, alerts(world)) == ("off", 0, [])


def test_good_data_is_saved_and_closes_the_alert(world: World) -> None:
    load(world, None)
    assert alerts(world)

    result = load(world, sample(ROW))

    assert (result.status, result.saved, alerts(world)) == ("ok", 1, [])
    [report] = world.repository.load_extra_data("MBB").reports
    assert report.report_date == date(2024, 1, 30)
    assert load(world, sample(ROW)).saved == 0


@pytest.mark.parametrize(
    "source", [None, SampleSource("", 403), SampleSource("<html>"), SampleSource("{}")]
)
def test_no_source_or_a_failing_one_only_opens_an_alert(
    world: World, source: SampleSource | None
) -> None:
    result = load(world, source)

    assert result.status == "missing"
    assert len(alerts(world)) == 1


def test_a_report_without_a_publication_date_is_dropped_with_the_reason(world: World) -> None:
    result = load(world, sample({**ROW, "published": None}, {**ROW, "quarter": "2023Q3"}))

    assert (result.status, result.saved) == ("partial", 1)
    [message] = alerts(world)
    assert "MBB 2023Q4" in message
    assert "ngày công bố" in message


def test_a_silent_revision_is_known_only_from_the_day_it_was_seen(world: World) -> None:
    """Nguồn sửa số cũ mà giữ nguyên ngày công bố: bản sửa mang ngày nạp, bản cũ giữ nguyên."""
    load(world, sample(ROW))
    load(world, sample({**ROW, "net_profit": 99}))
    load(world, sample({**ROW, "net_profit": 99}))

    today = world.clock.now().date()
    found = world.repository.load_extra_data("MBB").reports
    assert [(item.report_date, item.net_profit) for item in found] == [
        (date(2024, 1, 30), 10.0),
        (today, 99.0),
    ]


def test_an_analysis_that_needs_no_extra_data_is_unchanged_by_it(world: World) -> None:
    before = analyze(world)
    world.repository.save_extra_data(
        ExtraBatch(reports=reports(2021, [10.0] * 12)), source="x", at=world.clock.now()
    )

    after = analyze(world)

    def numbers(result: AnalyzeResult) -> list[tuple[Any, ...]]:
        return [
            (f.symbol, f.horizon, f.p_up, f.p_side, f.p_down, f.input_hash)
            for item in result.symbols
            for f in item.forecasts
        ]

    assert numbers(before) == numbers(after)


def published_early(symbol: str) -> tuple[QuarterReport, ...]:
    return reports(2021, [10.0 + n for n in range(13)], symbol=symbol)


def test_only_the_symbol_with_data_gets_a_fundamental_signal(world: World) -> None:
    """Tiêu chí 3 và 4: mã thiếu dữ liệu chỉ mất phương pháp này, các mã khác vẫn chạy."""
    without = analyze(world, OVERLAY)
    assert without.status == "ok"
    assert any("fundamental" in text for text in without.warnings)

    world.repository.save_extra_data(
        ExtraBatch(reports=published_early("MBB")), source="x", at=world.clock.now()
    )
    result = analyze(world, OVERLAY)

    assert result.status == "ok"
    assert all(len(item.forecasts) == 2 for item in result.symbols)
    used = {
        (item.symbol, s.horizon)
        for item in result.symbols
        for s in item.signals
        if s.analyzer_id == "fundamental"
    }
    assert used == {("MBB", "h20")}
    hashes = {item.symbol: item.forecasts[0].input_hash for item in result.symbols}
    old = {item.symbol: item.forecasts[0].input_hash for item in without.symbols}
    assert {name for name in SYMBOLS if hashes[name] != old[name]} == {"MBB"}


def test_the_backtest_gives_the_same_signal_as_the_daily_run(world: World) -> None:
    late = QuarterReport("MBB", "2024Q1", AS_OF + timedelta(days=1), -500.0, 1000.0)
    world.repository.save_extra_data(
        ExtraBatch(reports=(*published_early("MBB"), late)), source="x", at=world.clock.now()
    )
    daily = analyze(world, OVERLAY)
    [expected] = [
        s for item in daily.symbols for s in item.signals if s.analyzer_id == "fundamental"
    ]

    config = app_context(world).with_overlay(OVERLAY).config
    window = EvaluationWindow("w", date(2024, 6, 3), date(2024, 7, 31), 0, "reusable")
    settings = engine_settings(config, [window], locked=[])
    [instrument] = [i for i in config.universe.symbols if i.symbol == "MBB"]
    data = SymbolData(
        Instrument.model_validate(instrument.model_dump()),
        world.repository.load_bars("MBB"),
        tuple(a for a in world.repository.load_actions("MBB") if a.ex_date <= settings.cutoff),
    )
    factory = with_extra(
        forecast_model_factory(config), load_extra(world.repository, ["MBB"], settings.cutoff)
    )
    done = run_signals(
        factory,
        [cut_data(data, settings.cutoff)],
        index_bars=world.repository.load_index_bars("VNINDEX"),
        calendar=world.calendar,
        settings=settings,
    )

    rows = done.signals[done.signals["analyzer_id"] == "fundamental"]
    [row] = rows[pd.to_datetime(rows["as_of_date"]) == pd.Timestamp(AS_OF)].itertuples()
    assert set(rows["horizon"]) == {"h20"}
    assert (row.direction, row.strength, row.confidence) == (
        expected.direction,
        expected.strength,
        expected.confidence,
    )


def test_the_backtest_never_sees_data_after_the_cutoff(world: World) -> None:
    world.repository.save_extra_data(
        ExtraBatch(reports=published_early("MBB")), source="x", at=world.clock.now()
    )

    found = load_extra(world.repository, ["MBB", "VNM"], date(2022, 1, 1))

    assert found["VNM"] == ExtraData()
    assert found["MBB"].reports
    assert all((item.report_date or AS_OF) <= date(2022, 1, 1) for item in found["MBB"].reports)


@pytest.mark.parametrize("backfill", [False, True])
def test_the_daily_run_loads_extra_data_before_the_analysis_but_not_in_a_backfill(
    world: World, backfill: bool
) -> None:
    run_context.start_run()
    seen: list[tuple[date, int]] = []

    result = run_daily(
        app_context(world).analysis_setup(),
        source=world.source,
        repository=world.repository,
        sources=world.sources(),
        calendar=world.calendar,
        clock=world.clock,
        reports_dir=world.reports,
        session=AS_OF,
        steps=("analyze",),
        backfill=backfill,
        extra_data=lambda day: seen.append((day, len(world.repository.load_forecasts()))),
    )

    assert result.analysis is not None
    assert seen == ([] if backfill else [(AS_OF, 0)])


def test_the_app_finds_no_source_when_none_is_configured(world: World) -> None:
    context = app_context(world)
    on = context.config.data_source.model_copy(update={"extra": ExtraDataConfig(enabled=True)})
    enabled = replace(context, config=context.config.model_copy(update={"data_source": on}))

    assert context.extra_data(AS_OF).status == "off"
    assert enabled.extra_data(AS_OF).status == "missing"
