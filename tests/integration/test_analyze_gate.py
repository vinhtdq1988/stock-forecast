"""Cổng chất lượng khi phân tích (FR-024): mã có lỗi nghiêm trọng gần đây không có dự báo."""

from collections.abc import Iterator
from dataclasses import replace
from datetime import date
from pathlib import Path

import pytest

from stock_analysis.core import run_context
from stock_analysis.core.models import QualityIssue
from stock_analysis.pipeline.analyze import AnalyzeResult, SymbolAnalysis, run_analyze
from tests.helpers.analysis_world import app_context, build_template, copy_world
from tests.helpers.pipeline_world import SYMBOLS, World

AS_OF = date(2024, 6, 28)
EARLIER = date(2024, 6, 18)
OLD = date(2024, 5, 1)
BLOCKED = "VCB"


@pytest.fixture(scope="module")
def template(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return build_template(tmp_path_factory.mktemp("gate"))


@pytest.fixture
def world(template: Path, tmp_path: Path) -> Iterator[World]:
    found = copy_world(template, tmp_path / "world")
    with run_context.scope():
        yield found
    found.repository.close()


def add_error(world: World, day: date, symbol: str = BLOCKED, rule: str = "Q_OHLC_ORDER") -> None:
    [*_, latest] = world.repository.list_runs(step="quality", symbol=symbol, status="ok")
    world.repository.save_issues(
        [
            QualityIssue.model_validate(
                {
                    "run_id": latest.run_id,
                    "symbol": symbol,
                    "date": day,
                    "rule": rule,
                    "severity": "ERROR",
                    "message": "lỗi cố ý của test",
                }
            )
        ]
    )


def analyze(world: World, *, gate_enabled: bool = True, as_of: date = AS_OF) -> AnalyzeResult:
    run_context.start_run()
    setup = app_context(world).analysis_setup()
    config = setup.config
    gate = config.quality.gate.model_copy(update={"enabled": gate_enabled})
    quality = config.quality.model_copy(update={"gate": gate})
    setup = replace(setup, config=config.model_copy(update={"quality": quality}))
    return run_analyze(
        setup,
        repository=world.repository,
        calendar=world.calendar,
        clock=world.clock,
        manual=world.sources().manual,
        as_of=as_of,
    )


def item_of(result: AnalyzeResult, symbol: str) -> SymbolAnalysis:
    return next(item for item in result.symbols if item.symbol == symbol)


def test_a_symbol_with_a_recent_error_has_no_forecast_and_the_others_still_run(
    world: World,
) -> None:
    add_error(world, EARLIER)

    result = analyze(world)

    blocked = item_of(result, BLOCKED)
    assert blocked.skip_reasons == ()
    assert blocked.status == "blocked"
    assert blocked.forecasts == []
    assert any(
        "Q_OHLC_ORDER" in reason and EARLIER.isoformat() in reason
        for reason in blocked.blocked_reasons
    )
    others = [item for item in result.symbols if item.symbol != BLOCKED]
    assert len(others) == len(SYMBOLS) - 1
    assert all(item.status == "ok" and item.forecasts for item in others)
    assert world.repository.load_forecasts(run_id=result.run_id, symbol=BLOCKED) == []


def test_the_run_row_is_blocked_and_carries_the_reason(world: World) -> None:
    add_error(world, EARLIER)

    result = analyze(world)

    [row] = world.repository.list_runs(step="analyze", symbol=BLOCKED, status="blocked")
    assert row.run_id == result.run_id
    assert row.message is not None
    assert "Q_OHLC_ORDER" in row.message
    assert EARLIER.isoformat() in row.message


def test_an_error_after_as_of_does_not_block(world: World) -> None:
    add_error(world, AS_OF)

    result = analyze(world, as_of=date(2024, 6, 21))

    assert item_of(result, BLOCKED).status == "ok"


def test_an_error_older_than_twenty_sessions_does_not_block(world: World) -> None:
    add_error(world, OLD)

    assert item_of(analyze(world), BLOCKED).status == "ok"


def test_a_stale_check_is_reported_before_the_gate_is_looked_at(world: World) -> None:
    # `freshness` chưa đạt thì lý do là “chưa kiểm tra”, không phải “bị chặn”.
    add_error(world, EARLIER)
    world.ingest()

    blocked = item_of(analyze(world), BLOCKED)

    assert blocked.status == "skipped"
    assert blocked.blocked_reasons == ()


def test_turning_the_gate_off_gives_the_old_behaviour(world: World) -> None:
    add_error(world, EARLIER)

    result = analyze(world, gate_enabled=False)

    assert all(item.status == "ok" and item.forecasts for item in result.symbols)
    assert world.repository.list_runs(step="analyze", status="blocked") == []
