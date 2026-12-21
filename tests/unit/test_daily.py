"""Chạy đủ các bước cho một phiên: nạp, chất lượng, điều chỉnh, phân tích."""

from collections.abc import Iterator
from datetime import date
from pathlib import Path
from typing import Any

import pytest

from stock_analysis.core import run_context
from stock_analysis.pipeline.daily import DailyResult, run_daily
from tests.helpers.analysis_world import app_context
from tests.helpers.pipeline_world import SYMBOLS, World, create_world
from tests.helpers.scripted_source import ScriptedSource, with_source

SESSION = date(2024, 6, 28)  # thứ Sáu


@pytest.fixture
def world(tmp_path: Path) -> Iterator[tuple[World, ScriptedSource]]:
    created, source = with_source(create_world(tmp_path / "world"), tmp_path / "files")
    created.clock.set(created.clock.now().replace(year=2024, month=6, day=28, hour=22))
    yield created, source
    created.repository.close()


def daily(world: World, *, symbols: list[str] | None = None, **changes: Any) -> DailyResult:
    run_context.start_run()
    arguments: dict[str, Any] = {
        "source": world.source,
        "repository": world.repository,
        "sources": world.sources(),
        "calendar": world.calendar,
        "clock": world.clock,
        "reports_dir": world.reports,
        "session": SESSION,
        "symbols": symbols,
    }
    setup = app_context(world).analysis_setup()
    return run_daily(setup, **{**arguments, **changes})


def steps(world: World, run_id: str) -> list[str]:
    """Các bước theo thứ tự bắt đầu, mỗi bước một lần."""
    found: list[str] = []
    for run in world.repository.list_runs(run_id=run_id):
        if run.step not in found:
            found.append(run.step)
    return found


def test_every_step_runs_in_order_and_ten_forecasts_are_saved(
    world: tuple[World, ScriptedSource],
) -> None:
    created, source = world
    source.publish(SESSION)

    result = daily(created)

    assert result.status == "ok"
    assert steps(created, result.run_id) == [
        "ingest",
        "quality",
        "adjust",
        "analyze",
        "evaluate",
        "daily",
    ]
    forecasts = created.repository.load_forecasts()
    assert sorted((f.symbol, f.horizon) for f in forecasts) == sorted(
        (symbol, horizon) for symbol in SYMBOLS for horizon in ("h5", "h20")
    )
    assert all(f.live_eligible for f in forecasts)
    for step in ("ingest", "quality", "adjust", "analyze"):
        rows = created.repository.list_runs(run_id=result.run_id, step=step)
        assert {r.symbol for r in rows} >= set(SYMBOLS)
        assert {r.status for r in rows} == {"ok"}


def test_a_total_row_records_the_session_and_the_model_version(
    world: tuple[World, ScriptedSource],
) -> None:
    created, source = world
    source.publish(SESSION)

    result = daily(created)

    [row] = created.repository.list_runs(run_id=result.run_id, step="daily")
    assert (row.symbol, row.target_session, row.status, row.trigger) == (
        "*",
        SESSION,
        "ok",
        "manual",
    )
    version = created.repository.load_forecasts()[0].model_spec_version
    assert version is not None
    assert version in (row.message or "")


def test_a_declared_event_day_is_not_reported_as_a_price_jump(
    world: tuple[World, ScriptedSource],
) -> None:
    created, source = world
    source.publish(SESSION)
    # Ngày không hưởng quyền nhập tay, giá ở file mẫu đã tự điều chỉnh theo nguồn.
    created.actions_file.write_text(
        "- symbol: MBB\n  ex_date: 2024-05-02\n  type: cash_dividend\n  amount: 500\n"
        "  source_ref: thông báo\n",
        encoding="utf-8",
    )

    result = daily(created)

    jumps = [
        issue
        for issue in created.repository.load_issues(run_id=result.run_id, symbol="MBB")
        if issue.rule == "Q_PRICE_JUMP"
    ]
    assert all(issue.date != date(2024, 5, 2) for issue in jumps)
    assert result.status == "ok"


def test_one_symbol_failing_at_ingest_leaves_the_other_four(
    world: tuple[World, ScriptedSource], monkeypatch: pytest.MonkeyPatch
) -> None:
    created, source = world
    source.publish(SESSION)
    read = source.read_bars

    def broken(files: Any, symbols: Any) -> Any:
        batch = read(files, symbols)
        batch.symbol_errors["VCB"] = "dòng hỏng giả"
        return batch

    monkeypatch.setattr(source, "read_bars", broken)

    result = daily(created)

    assert result.status == "partial"
    assert {f.symbol for f in created.repository.load_forecasts()} == set(SYMBOLS) - {"VCB"}
    [ingest] = created.repository.list_runs(run_id=result.run_id, step="ingest", symbol="VCB")
    assert ingest.status == "failed"
    assert created.repository.list_runs(run_id=result.run_id, step="quality", symbol="VCB") == []
    assert "VCB" in result.missing


def test_only_the_requested_symbols_are_analyzed(world: tuple[World, ScriptedSource]) -> None:
    created, source = world
    source.publish(SESSION)

    result = daily(created, symbols=["SSI", "VNM"])

    assert result.status == "ok"
    assert {f.symbol for f in created.repository.load_forecasts()} == {"SSI", "VNM"}
    assert {r.symbol for r in created.repository.list_runs(step="analyze")} == {"SSI", "VNM"}


def test_running_again_adds_no_duplicate_prices(world: tuple[World, ScriptedSource]) -> None:
    created, source = world
    source.publish(SESSION)
    daily(created)
    before = {symbol: created.repository.load_bars(symbol) for symbol in SYMBOLS}

    second = daily(created)

    assert second.status == "ok"
    for symbol, table in before.items():
        assert created.repository.load_bars(symbol).equals(table)
    assert len(created.repository.load_forecasts()) == 20


def test_a_session_whose_file_is_not_out_yet_is_waiting(
    world: tuple[World, ScriptedSource],
) -> None:
    created, _ = world

    result = daily(created)

    assert result.status == "waiting"
    assert "Chưa có file" in result.message
    [row] = created.repository.list_runs(run_id=result.run_id, step="daily")
    assert (row.status, row.target_session) == ("waiting", SESSION)
    assert created.repository.load_forecasts() == []


def test_a_symbol_missing_the_day_is_pending_with_its_reason(
    world: tuple[World, ScriptedSource],
) -> None:
    created, source = world
    source.publish(SESSION, missing=[("VNM", SESSION)])

    result = daily(created)

    assert result.status == "partial"
    assert list(result.missing) == ["VNM"]
    assert "không có giá" in result.missing["VNM"]


def test_the_evaluation_summary_is_part_of_the_result(
    world: tuple[World, ScriptedSource],
) -> None:
    created, source = world
    source.publish(SESSION)

    result = daily(created)

    assert result.evaluation is not None
    assert result.evaluation_error is None
    # Phiên đầu tiên: chưa dự báo nào đáo hạn.
    assert (result.evaluation.scored, result.evaluation.pending) == (0, 10)
    assert result.evaluation.data_day == SESSION
    rows = created.repository.list_runs(run_id=result.run_id, step="evaluate")
    assert {r.symbol for r in rows} == set(SYMBOLS)


def test_a_waiting_source_does_not_evaluate(world: tuple[World, ScriptedSource]) -> None:
    created, _ = world

    result = daily(created)

    assert result.evaluation is None
    assert created.repository.list_runs(run_id=result.run_id, step="evaluate") == []


def test_a_failing_evaluation_keeps_the_forecasts_and_the_status(
    world: tuple[World, ScriptedSource], monkeypatch: pytest.MonkeyPatch
) -> None:
    created, source = world
    source.publish(SESSION)

    def broken(*args: Any, **kwargs: Any) -> None:
        raise RuntimeError("chấm điểm hỏng giả")

    monkeypatch.setattr("stock_analysis.pipeline.daily.run_evaluate", broken)

    result = daily(created)

    assert result.status == "ok"
    assert result.evaluation is None
    assert "chấm điểm hỏng giả" in (result.evaluation_error or "")
    assert len(created.repository.load_forecasts()) == 10
    [row] = created.repository.list_runs(run_id=result.run_id, step="evaluate")
    assert (row.symbol, row.status) == ("*", "failed")
    assert "chấm điểm hỏng giả" in (row.message or "")
    [total] = created.repository.list_runs(run_id=result.run_id, step="daily")
    assert total.status == "ok"


def test_a_step_that_crashes_still_leaves_the_reason_in_the_total_row(
    world: tuple[World, ScriptedSource], monkeypatch: pytest.MonkeyPatch
) -> None:
    created, source = world

    def broken(session: date) -> None:
        raise RuntimeError("mất mạng")

    monkeypatch.setattr(source, "fetch", broken)

    with pytest.raises(RuntimeError, match="mất mạng"):
        daily(created)

    [row] = created.repository.list_runs(step="daily")
    assert (row.status, row.target_session) == ("failed", SESSION)
    assert "RuntimeError: mất mạng" in (row.message or "")
