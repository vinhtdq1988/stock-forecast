"""`run_scorecard` trên cơ sở dữ liệu thật: mỗi model spec một snapshot, tìm backtest, tính lại
được, và bước phụ `monitor` gọi scorecard sau `run_monitor` (FR-019)."""

import uuid
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import pytest

from stock_analysis.adapters.storage.artifacts import FileArtifactStore
from stock_analysis.cli import composition
from stock_analysis.core.models import BacktestRun, BacktestStatus, Experiment, ScorecardSnapshot
from stock_analysis.pipeline.scorecard import NO_OUTCOMES, ScorecardResult, run_scorecard
from stock_analysis.pipeline.steps import PostStep, StepContext
from tests.helpers.analysis_world import app_context
from tests.helpers.backtest_frames import forecasts
from tests.helpers.pipeline_world import World, create_world
from tests.helpers.scorecard_rows import NOW, scored_rows, stable_forecasts, store_scored

SPEC_A, SPEC_B = "specAAAAAAAA", "specBBBBBBBB"
CODE = "abc123def456"


@pytest.fixture
def world(tmp_path: Path) -> Iterator[World]:
    created = create_world(tmp_path / "world")
    yield created
    created.repository.close()


def run(world: World, **changes: Any) -> ScorecardResult:
    arguments: dict[str, Any] = {
        "repository": world.repository,
        "artifacts": FileArtifactStore(world.directory / "artifacts"),
        "config": world.config,
        "clock": world.clock,
        "code_version": CODE,
    }
    return run_scorecard(**{**arguments, **changes})


def headline(
    snapshot: ScorecardSnapshot, window: str = "all", horizon: str = "h5"
) -> dict[str, Any]:
    (found,) = [
        cell
        for cell in snapshot.payload["cells"]
        if (cell["kind"], cell["horizon"], cell["window"]) == ("all", horizon, window)
    ]
    return found


def snapshots_of(world: World) -> dict[str, ScorecardSnapshot]:
    return {item.model_spec_version: item for item in world.repository.list_snapshots()}


def two_specs() -> dict[str, list[Any]]:
    return {
        SPEC_A: scored_rows(forecasts(), spec=SPEC_A),
        SPEC_B: scored_rows(stable_forecasts(70, seed=1), spec=SPEC_B),
    }


def add_backtest(
    world: World,
    spec: str,
    *,
    days: int = 400,
    status: BacktestStatus = "ok",
    age: int = 0,
    save: bool = True,
) -> str:
    """Một lần backtest đã lưu cho `spec`; `age` càng lớn càng cũ. `save=False` không ghi file."""
    run_id = str(uuid.uuid4())
    if save:
        FileArtifactStore(world.directory / "artifacts").save_backtest(
            run_id,
            forecasts=stable_forecasts(days, seed=5),
            metrics={},
            config_yaml="",
            report="",
            figures={},
        )
    world.repository.save_backtest_run(
        BacktestRun(
            run_id=run_id,
            experiment_id="exp-1",
            config_version=f"cfg-{spec}",
            model_spec_version=spec,
            code_version="abc123",
            seed=1,
            data_hash="d" * 64,
            raw_files_until=NOW,
            period="2017-01-01..2017-12-31",
            windows=("2017H1",),
            status=status,
            result_hash=None if status == "failed" else "r" * 64,
            created_at=NOW - timedelta(days=age),
        )
    )
    return run_id


def add_experiment(world: World) -> None:
    world.repository.create_experiment(
        Experiment(
            experiment_id="exp-1",
            registered_at=NOW,
            hypothesis="giả thuyết",
            success_criteria="tiêu chí",
        )
    )


def test_two_model_specs_give_two_snapshots_that_are_never_merged(world: World) -> None:
    store_scored(world.repository, two_specs())

    result = run(world)

    assert result.written == {SPEC_A: "inserted", SPEC_B: "inserted"}
    found = snapshots_of(world)
    assert set(found) == {SPEC_A, SPEC_B}
    assert headline(found[SPEC_A])["n"] == 148
    assert headline(found[SPEC_B])["n"] == 70
    assert found[SPEC_A].code_version == CODE
    assert found[SPEC_A].run_id == result.run_id


def test_the_data_day_is_the_latest_maturity_date_with_an_outcome(world: World) -> None:
    store_scored(world.repository, two_specs())

    run(world)

    found = snapshots_of(world)
    latest = max(row.outcome.target_date or date.min for row in two_specs()[SPEC_A])
    assert found[SPEC_A].data_day == latest
    latest_b = max(row.outcome.target_date or date.min for row in two_specs()[SPEC_B])
    assert found[SPEC_B].data_day == latest_b != latest


def test_suspect_results_are_left_out(world: World) -> None:
    rows = scored_rows(forecasts(), spec=SPEC_A)
    suspect = scored_rows(forecasts(("ZZZ",)), spec=SPEC_A, status="suspect")
    store_scored(world.repository, {SPEC_A: [*rows, *suspect]})

    run(world)

    snapshot = snapshots_of(world)[SPEC_A]
    assert headline(snapshot)["n"] == 148
    scopes = {cell["scope"] for cell in snapshot.payload["cells"] if cell["kind"] == "symbol"}
    assert scopes == {"AAA", "BBB"}


def test_a_model_spec_with_only_suspect_results_has_no_snapshot(world: World) -> None:
    store_scored(
        world.repository,
        {
            SPEC_A: scored_rows(forecasts(), spec=SPEC_A),
            SPEC_B: scored_rows(forecasts(), spec=SPEC_B, status="suspect"),
        },
    )

    result = run(world)

    assert list(result.written) == [SPEC_A]
    assert set(snapshots_of(world)) == {SPEC_A}


def test_with_no_matured_forecast_nothing_is_written_and_it_says_so(world: World) -> None:
    result = run(world)

    assert result.snapshots == []
    assert result.written == {}
    assert NO_OUTCOMES in result.summary
    assert world.repository.list_snapshots() == []


def test_the_same_data_gives_the_same_snapshot_and_a_second_run_writes_nothing(
    world: World, tmp_path: Path
) -> None:
    store_scored(world.repository, two_specs())
    first = run(world)

    second = run(world)

    assert second.written == {SPEC_A: "unchanged", SPEC_B: "unchanged"}
    assert len(world.repository.list_snapshots()) == 2

    other = create_world(tmp_path / "other")
    try:
        store_scored(other.repository, two_specs())
        run(other)
        mine, theirs = snapshots_of(world)[SPEC_A], snapshots_of(other)[SPEC_A]
    finally:
        other.repository.close()
    assert theirs.payload == mine.payload
    assert theirs.outcomes_digest == mine.outcomes_digest
    assert first.snapshots[0].payload == mine.payload


def test_a_change_in_the_inputs_replaces_the_snapshot_of_that_day(world: World) -> None:
    store_scored(world.repository, {SPEC_A: scored_rows(forecasts(), spec=SPEC_A)})
    run(world)
    [before] = world.repository.list_snapshots()
    monitoring = world.config.monitoring.model_copy(update={"min_effective_samples": 2})
    changed = world.config.model_copy(update={"monitoring": monitoring})

    result = run(world, config=changed)

    assert result.written == {SPEC_A: "replaced"}
    [after] = world.repository.list_snapshots()
    assert after.data_day == before.data_day
    assert after.outcomes_digest != before.outcomes_digest


def test_the_seed_comes_from_the_backtest_seed_and_the_data_day(world: World) -> None:
    store_scored(world.repository, {SPEC_A: scored_rows(forecasts(), spec=SPEC_A)})
    run(world)
    [mine] = world.repository.list_snapshots()
    reseeded = world.config.backtest.model_copy(update={"seed": world.config.backtest.seed + 1})

    result = run(world, config=world.config.model_copy(update={"backtest": reseeded}))

    assert result.written == {SPEC_A: "replaced"}
    [other] = world.repository.list_snapshots()
    mine_metrics = headline(mine)["metrics"]["balanced_accuracy"]
    other_metrics = headline(other)["metrics"]["balanced_accuracy"]
    assert mine_metrics["ci"] != other_metrics["ci"]
    assert mine_metrics["value"] == other_metrics["value"]


def test_the_band_comes_from_the_latest_ok_backtest_with_the_same_model_spec(world: World) -> None:
    store_scored(world.repository, two_specs())
    add_experiment(world)
    add_backtest(world, SPEC_A, age=30)
    newest_ok = add_backtest(world, SPEC_A, age=10)
    add_backtest(world, SPEC_A, age=1, status="failed", save=False)
    other_spec = add_backtest(world, SPEC_B, age=50)

    run(world)

    found = snapshots_of(world)
    assert found[SPEC_A].backtest_run_id == newest_ok
    assert found[SPEC_B].backtest_run_id == other_spec
    metrics = headline(found[SPEC_A])["metrics"]
    for name in ("balanced_accuracy", "brier", "directional_diff"):
        assert metrics[name]["band"] is not None
        assert metrics[name]["position"] in {"within", "below", "above"}
    assert found[SPEC_A].payload["band_reason"] is None


def test_without_a_backtest_the_band_is_empty_with_the_reason(world: World) -> None:
    store_scored(world.repository, two_specs())
    add_experiment(world)
    # Backtest của model spec khác không được dùng cho model spec A.
    add_backtest(world, SPEC_B)

    run(world)

    snapshot = snapshots_of(world)[SPEC_A]
    assert snapshot.backtest_run_id is None
    assert snapshot.payload["band_reason"] == "no_backtest"
    assert headline(snapshot)["metrics"]["brier"]["band"] is None


def test_an_unreadable_backtest_does_not_stop_the_scorecard(world: World) -> None:
    store_scored(world.repository, {SPEC_A: scored_rows(forecasts(), spec=SPEC_A)})
    add_experiment(world)
    add_backtest(world, SPEC_A, save=False)  # có dòng trong sổ nhưng không có file

    result = run(world)

    assert result.written == {SPEC_A: "inserted"}
    snapshot = snapshots_of(world)[SPEC_A]
    assert snapshot.backtest_run_id is None
    assert snapshot.payload["band_reason"] == "no_backtest"


# --- bước phụ `monitor` ----------------------------------------------------------------------


@dataclass
class Calls:
    names: list[str]


def step_context() -> StepContext:
    return StepContext(
        session=date(2026, 12, 18),
        run_id=str(uuid.uuid4()),
        trigger="manual",
        notify=True,
        symbols=(),
    )


@pytest.fixture
def calls(monkeypatch: pytest.MonkeyPatch) -> Callable[..., Calls]:
    """Thay `run_monitor` và `run_scorecard` của `composition` bằng bản ghi lại lần gọi."""

    def install(*, monitor_fails: bool = False, scorecard_fails: bool = False) -> Calls:
        found = Calls([])

        @dataclass
        class Summary:
            summary: str

        def fake_monitor(**_: Any) -> Summary:
            found.names.append("monitor")
            if monitor_fails:
                raise RuntimeError("monitor hỏng giả")
            return Summary("monitor xong")

        def fake_scorecard(**_: Any) -> Summary:
            found.names.append("scorecard")
            if scorecard_fails:
                raise RuntimeError("scorecard hỏng giả")
            return Summary("scorecard xong")

        monkeypatch.setattr(composition, "run_monitor", fake_monitor)
        monkeypatch.setattr(composition, "run_scorecard", fake_scorecard)
        return found

    return install


def monitor_step(world: World) -> PostStep:
    """Bước `monitor` trong danh sách bước phụ (còn có bước `report`)."""
    return next(step for step in app_context(world).post_steps() if step.name == "monitor")


def test_the_monitor_step_runs_the_scorecard_after_the_monitor(
    world: World, calls: Callable[..., Calls]
) -> None:
    found = calls()
    step = monitor_step(world)

    outcome = step.run(step_context())

    assert step.name == "monitor"
    assert found.names == ["monitor", "scorecard"]
    assert "monitor xong" in outcome.message
    assert "scorecard xong" in outcome.message


def test_a_failing_monitor_does_not_stop_the_scorecard(
    world: World, calls: Callable[..., Calls]
) -> None:
    found = calls(monitor_fails=True)
    step = monitor_step(world)

    with pytest.raises(RuntimeError) as error:
        step.run(step_context())

    assert found.names == ["monitor", "scorecard"]
    assert "monitor hỏng giả" in str(error.value)


def test_a_failing_scorecard_does_not_undo_the_monitor(
    world: World, calls: Callable[..., Calls]
) -> None:
    found = calls(scorecard_fails=True)
    step = monitor_step(world)

    with pytest.raises(RuntimeError) as error:
        step.run(step_context())

    assert found.names == ["monitor", "scorecard"]
    assert "scorecard hỏng giả" in str(error.value)
    assert "monitor xong" in str(error.value)


def test_the_real_monitor_step_saves_the_snapshots(world: World) -> None:
    store_scored(world.repository, {SPEC_A: scored_rows(forecasts(), spec=SPEC_A)})
    step = monitor_step(world)

    outcome = step.run(step_context())

    assert "scorecard" in outcome.message
    assert set(snapshots_of(world)) == {SPEC_A}
