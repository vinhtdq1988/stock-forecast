"""Chạy đủ các bước cho một phiên: nạp, chất lượng, điều chỉnh, phân tích."""

from collections.abc import Iterator
from datetime import date
from pathlib import Path
from typing import Any

import pytest

from stock_analysis.core import run_context
from stock_analysis.pipeline.daily import DailyResult, run_daily
from stock_analysis.pipeline.steps import PostStep, StepContext, StepOutcome
from tests.helpers.analysis_world import app_context
from tests.helpers.learned import event, state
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


def recording_step(name: str, calls: list[StepContext], *, fail: bool = False) -> PostStep:
    """Bước phụ giả: ghi lại ngữ cảnh nhận được, và ném lỗi nếu `fail`."""

    def run(context: StepContext) -> StepOutcome:
        calls.append(context)
        if fail:
            raise RuntimeError(f"{name} hỏng giả")
        return StepOutcome(f"{name} xong")

    return PostStep(name, run)


def test_a_failing_post_step_keeps_the_forecasts_the_status_and_the_next_step(
    world: tuple[World, ScriptedSource],
) -> None:
    created, source = world
    source.publish(SESSION)
    calls: list[StepContext] = []
    post = [recording_step("report", calls), recording_step("learn", calls, fail=True)]

    result = daily(created, post_steps=post)

    assert result.status == "ok"
    assert len(created.repository.load_forecasts()) == 10
    [learn] = created.repository.list_runs(run_id=result.run_id, step="learn")
    assert (learn.status, learn.symbol, learn.target_session) == ("failed", "*", SESSION)
    assert "learn hỏng giả" in (learn.message or "")
    [report] = created.repository.list_runs(run_id=result.run_id, step="report")
    assert (report.status, report.message) == ("ok", "report xong")
    assert [(step.name, step.status) for step in result.post_steps] == [
        ("learn", "failed"),
        ("report", "ok"),
    ]
    assert [call.run_id for call in calls] == [result.run_id] * 2
    [total] = created.repository.list_runs(run_id=result.run_id, step="daily")
    assert total.status == "ok"


def test_the_real_monitor_runs_as_a_post_step_and_writes_its_row(
    world: tuple[World, ScriptedSource],
) -> None:
    created, source = world
    source.publish(SESSION)

    result = daily(created, post_steps=app_context(created).post_steps())

    assert result.status == "ok"
    assert [(step.name, step.status) for step in result.post_steps] == [
        ("monitor", "ok"),
        ("report", "ok"),
    ]
    [row] = created.repository.list_runs(run_id=result.run_id, step="monitor")
    assert (row.status, row.symbol, row.target_session) == ("ok", "*", SESSION)
    # Dòng của `run_daily` và của `run_monitor` chung một khóa nên chỉ có một dòng.
    assert len(created.repository.list_runs(step="monitor")) == 1


def test_the_real_learn_step_failing_keeps_the_state_and_the_report(
    world: tuple[World, ScriptedSource], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    created, source = world
    source.publish(SESSION)
    learning = created.config.learning.model_copy(update={"enabled": True})
    storage = created.config.storage.model_copy(update={"artifacts_dir": tmp_path / "artifacts"})
    # `monitor` chỉ xét các phiên từ `active_from`.
    schedule = created.config.schedule.model_copy(update={"active_from": SESSION})
    created.config = created.config.model_copy(
        update={"learning": learning, "storage": storage, "schedule": schedule}
    )
    context = app_context(created)
    repository = created.repository
    repository.save_learned_state(
        state("old", model_spec_version=context.model_spec_version),
        [event("old", "created", 0), event("old", "approved", 1)],
    )
    before = (repository.load_learned_states(), repository.load_state_events())

    def broken(*args: Any, **kwargs: Any) -> Any:
        raise RuntimeError("tái học hỏng giả")

    monkeypatch.setattr("stock_analysis.pipeline.learn.collect_signals", broken)

    result = daily(created, post_steps=context.post_steps())

    assert [(step.name, step.status) for step in result.post_steps] == [
        ("monitor", "ok"),
        ("learn", "failed"),
        ("report", "ok"),
    ]
    assert result.status == "ok"
    assert (repository.load_learned_states(), repository.load_state_events()) == before
    assert {f.learned_state_version for f in repository.load_forecasts()} == {"old"}
    [row] = repository.list_runs(run_id=result.run_id, step="learn")
    assert row.status == "failed"
    assert "tái học hỏng giả" in (row.message or "")

    # Lần `monitor` kế tiếp mở cảnh báo cho bước lỗi.
    context.monitor()
    assert any(
        alert.kind == "pipeline_failed" and "learn" in alert.message
        for alert in repository.list_alerts()
    )


def test_a_step_without_a_registered_post_step_leaves_no_row(
    world: tuple[World, ScriptedSource],
) -> None:
    created, source = world
    source.publish(SESSION)

    result = daily(created)

    assert result.post_steps == []
    for step in ("monitor", "learn", "report"):
        assert created.repository.list_runs(run_id=result.run_id, step=step) == []


def test_a_post_step_runs_only_when_it_is_selected(world: tuple[World, ScriptedSource]) -> None:
    created, source = world
    source.publish(SESSION)
    calls: list[StepContext] = []

    daily(created, post_steps=[recording_step("report", calls)], steps=["evaluate", "monitor"])

    assert calls == []


def test_a_waiting_source_runs_no_post_step(world: tuple[World, ScriptedSource]) -> None:
    created, _ = world
    calls: list[StepContext] = []

    result = daily(created, post_steps=[recording_step("report", calls)])

    assert result.status == "waiting"
    assert calls == []


def test_a_normal_run_lets_post_steps_notify_and_a_backfill_does_not(
    world: tuple[World, ScriptedSource],
) -> None:
    created, source = world
    source.publish(SESSION)
    calls: list[StepContext] = []
    post = [recording_step("report", calls)]

    daily(created, post_steps=post)
    daily(created, post_steps=post, backfill=True)

    assert [call.notify for call in calls] == [True, False]


def test_a_backfill_never_learns_and_says_so(world: tuple[World, ScriptedSource]) -> None:
    created, source = world
    source.publish(SESSION)
    calls: list[StepContext] = []
    post = [recording_step("learn", calls), recording_step("report", calls)]

    result = daily(created, post_steps=post, steps=["learn"], backfill=True)

    assert calls == []
    [skipped] = result.post_steps
    assert (skipped.name, skipped.status) == ("learn", "ok")
    assert "chạy bù" in skipped.message
    assert created.repository.list_runs(step="learn") == []


def test_a_backfill_is_complete_when_every_horizon_has_a_forecast_in_this_run(
    world: tuple[World, ScriptedSource],
) -> None:
    created, source = world
    source.publish(SESSION)
    # Giờ đã quá giờ mở cửa phiên kế tiếp: dự báo bù không bao giờ là dự báo thật.
    created.clock.set(created.clock.now().replace(day=1, month=7))

    normal = daily(created)
    backfilled = daily(created, backfill=True)

    assert not any(f.live_eligible for f in created.repository.load_forecasts())
    assert normal.status == "failed"
    assert backfilled.status == "ok"
    assert backfilled.missing == {}


def test_a_backfill_with_a_symbol_missing_the_day_is_partial(
    world: tuple[World, ScriptedSource],
) -> None:
    created, source = world
    source.publish(SESSION, missing=[("VNM", SESSION)])
    created.clock.set(created.clock.now().replace(day=1, month=7))

    result = daily(created, backfill=True)

    assert result.status == "partial"
    assert list(result.missing) == ["VNM"]


def test_a_run_without_the_analyze_step_makes_no_forecast(
    world: tuple[World, ScriptedSource],
) -> None:
    created, source = world
    source.publish(SESSION)

    result = daily(created, steps=["ingest", "quality", "adjust"])

    assert result.status == "ok"
    assert created.repository.load_forecasts() == []
    assert created.repository.list_runs(run_id=result.run_id, step="analyze") == []
    assert created.repository.list_runs(run_id=result.run_id, step="evaluate") == []


def test_a_run_without_the_ingest_step_never_calls_the_source(
    world: tuple[World, ScriptedSource],
) -> None:
    created, source = world
    source.publish(SESSION)
    daily(created)
    calls = len(source.fetches)

    result = daily(created, steps=["analyze"])

    assert len(source.fetches) == calls
    assert created.repository.list_runs(run_id=result.run_id, step="ingest") == []
    assert len(created.repository.load_forecasts()) == 20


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
