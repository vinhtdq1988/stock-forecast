"""Một lần backtest trọn vẹn trên dữ liệu giả (US4)."""

from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import pandas as pd
import pytest
import yaml

from stock_analysis.core.errors import ConfigError, StockAnalysisError
from stock_analysis.core.models import EXPLORATION, CorporateAction
from stock_analysis.pipeline.backtest import BacktestOutcome, BacktestRequest, run_backtest
from stock_analysis.pipeline.experiments import register_experiment
from tests.helpers.backtest_world import (
    LOADED_AT,
    SYMBOLS,
    BacktestWorld,
    calendar,
    create_backtest_world,
)

ALL_OPEN = ("2020-01", "2020-02")


def register(world: BacktestWorld, name: str = "phase1", **changes: object) -> None:
    register_experiment(
        world.repository,
        config=world.config,
        calendar=calendar(),
        experiment_id=name,
        hypothesis="h5 tốt hơn đoán mò",
        criteria="mục 11",
        now=world.clock.now(),
        **changes,  # type: ignore[arg-type]  # **dict có kiểu rộng
    )


def backtest(world: BacktestWorld, **request: object) -> BacktestOutcome:
    context = world.context()
    return run_backtest(
        context.backtest_setup(),
        repository=context.repository,
        artifacts=context.artifact_store(),
        calendar=context.calendar,
        clock=context.clock,
        manual=context.manual_actions(),
        request=BacktestRequest(**request),  # type: ignore[arg-type]  # **dict có kiểu rộng
    )


@pytest.fixture
def world(tmp_path: Path) -> Iterator[BacktestWorld]:
    found = create_backtest_world(tmp_path / "world")
    register(found)
    yield found
    found.repository.close()


@pytest.fixture(scope="module")
def shared(tmp_path_factory: pytest.TempPathFactory) -> Iterator[BacktestWorld]:
    """Thế giới dùng chung cho các test chỉ đọc kết quả của một lần chạy."""
    found = create_backtest_world(tmp_path_factory.mktemp("usecase") / "world")
    register(found)
    yield found
    found.repository.close()


@pytest.fixture(scope="module")
def first(shared: BacktestWorld) -> BacktestOutcome:
    return backtest(shared)


def test_without_an_experiment_the_run_goes_to_exploration(
    shared: BacktestWorld, first: BacktestOutcome
) -> None:
    run = shared.repository.get_backtest_run(first.run.run_id)

    assert run is not None
    assert (run.experiment_id, run.status) == (EXPLORATION, "ok")
    assert run.result_hash == first.run.result_hash
    assert run.artifacts_path == first.run.artifacts_path
    assert run.period == "2020-01-01..2020-02-29"
    assert run.seed == shared.config.backtest.seed


def test_only_unlocked_windows_are_used_without_holdout(
    shared: BacktestWorld, first: BacktestOutcome
) -> None:
    frame = pd.read_parquet(Path(first.run.artifacts_path or "") / "forecasts.parquet")

    assert first.run.windows == ALL_OPEN
    assert max(frame["as_of_date"]) <= date(2020, 2, 29)
    assert sorted(frame["symbol"].unique()) == SYMBOLS
    assert set(frame["run_id"]) == {first.run.run_id}
    assert shared.repository.list_holdout_usage() == []


def test_no_events_entered_still_runs_and_reports_the_unverified_count(
    first: BacktestOutcome,
) -> None:
    assert "0 sự kiện" in first.report
    assert "chưa xác minh" in first.report
    assert first.metrics["warnings"][3].startswith("Số sự kiện doanh nghiệp chưa xác minh")


def test_two_runs_give_the_same_hash_even_with_another_variant_between(
    world: BacktestWorld,
) -> None:
    one = backtest(world)
    original = world.config_file.read_text(encoding="utf-8")
    world.reload(aggregator={"p_min": 0.45})
    other = backtest(world)
    world.config_file.write_text(original, encoding="utf-8")
    world.reload()
    two = backtest(world)

    assert two.run.result_hash == one.run.result_hash
    assert two.run.data_hash == one.run.data_hash
    assert other.run.result_hash != one.run.result_hash
    assert (one.metrics["n_variants"], two.metrics["n_variants"]) == (1, 2)


def test_a_full_run_has_a_next_step_and_locks_a_named_experiment(world: BacktestWorld) -> None:
    outcome = backtest(world, experiment_id="phase1")

    assert outcome.metrics["next_step"] in {
        "phase_2_full",
        "revise_analyzers",
        "collect_live_forecasts",
    }
    assert outcome.metrics["next_step_reason"] is None
    experiment = world.repository.get_experiment("phase1")
    assert experiment is not None
    assert experiment.status == "locked"
    assert experiment.result
    assert "h5" in experiment.result


def test_the_config_next_to_the_report_reloads_to_the_same_version(
    shared: BacktestWorld, first: BacktestOutcome
) -> None:
    from stock_analysis.config.loader import load_config
    from tests.helpers.backtest_world import ROOT

    saved = Path(first.run.artifacts_path or "") / "config.yaml"

    assert load_config(saved, base_dir=ROOT, env={}) == shared.config


def test_opening_the_holdout_runs_one_window_at_a_time(world: BacktestWorld) -> None:
    march = backtest(world, experiment_id="phase1", open_holdout=True)
    april = backtest(world, experiment_id="phase1", open_holdout=True)

    assert march.run.windows == ("2020-03",)
    assert april.run.windows == ("2020-04",)
    assert march.metrics["next_step"] is None
    assert march.metrics["next_step_reason"]
    assert "chỉ để xác nhận" in march.report
    assert [u.window_id for u in world.repository.list_holdout_usage()] == ["2020-03", "2020-04"]
    with pytest.raises(ConfigError, match="Không còn cửa sổ khóa"):
        backtest(world, experiment_id="phase1", open_holdout=True)


def test_replaying_a_holdout_run_gives_the_same_hash_and_opens_nothing(
    world: BacktestWorld,
) -> None:
    opened = backtest(world, experiment_id="phase1", open_holdout=True)

    again = backtest(world, experiment_id="phase1", start=date(2020, 3, 1), end=date(2020, 3, 31))

    assert again.run.result_hash == opened.run.result_hash
    assert len(world.repository.list_holdout_usage()) == 1


def test_a_named_experiment_keeps_its_region_after_a_window_is_opened(
    world: BacktestWorld,
) -> None:
    backtest(world, experiment_id="phase1", open_holdout=True)

    outcome = backtest(world, experiment_id="phase1")

    assert outcome.run.windows == ALL_OPEN


def test_a_window_outside_the_region_is_refused_for_a_named_experiment(
    world: BacktestWorld,
) -> None:
    register(world, "chi-thang-1", data_region=("2020-01",))

    with pytest.raises(ConfigError, match="thí nghiệm mới"):
        backtest(world, experiment_id="chi-thang-1", start=date(2020, 2, 1), end=date(2020, 2, 29))
    assert world.repository.list_backtest_runs() == []


def test_an_event_after_the_cutoff_does_not_change_the_hash(world: BacktestWorld) -> None:
    before = backtest(world)
    later = CorporateAction(
        symbol="AAA", ex_date=date(2020, 4, 1), type="cash_dividend", amount=500, source="manual"
    )
    entry = later.model_dump(include={"symbol", "ex_date", "type", "amount"})
    world.actions_file.write_text(yaml.safe_dump([entry]), encoding="utf-8")
    world.repository.save_symbol_actions("AAA", [later])
    world.mark_checked(LOADED_AT + timedelta(minutes=10))

    after = backtest(world)

    assert after.run.result_hash == before.run.result_hash
    assert after.run.config_version != before.run.config_version


def test_an_interrupted_run_still_counts_the_window_as_opened(
    world: BacktestWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    from stock_analysis.pipeline import backtest as module

    def stop(*args: object, **kwargs: object) -> None:
        raise KeyboardInterrupt

    monkeypatch.setattr(module, "run_engine", stop)
    with pytest.raises(KeyboardInterrupt):
        backtest(world, experiment_id="phase1", open_holdout=True)

    assert [u.window_id for u in world.repository.list_holdout_usage()] == ["2020-03"]


def test_declining_the_confirmation_opens_nothing(world: BacktestWorld) -> None:
    context = world.context()

    with pytest.raises(ConfigError, match="--yes"):
        run_backtest(
            context.backtest_setup(),
            repository=context.repository,
            artifacts=context.artifact_store(),
            calendar=context.calendar,
            clock=context.clock,
            manual=context.manual_actions(),
            request=BacktestRequest(experiment_id="phase1", open_holdout=True),
            confirm=lambda window, remaining: False,
        )

    assert world.repository.list_holdout_usage() == []


def test_changing_a_price_in_range_changes_the_data_hash(world: BacktestWorld) -> None:
    before = backtest(world)
    bars = world.repository.load_bars("AAA")
    row = bars[bars["date"] == pd.Timestamp("2020-01-15")].copy()
    row[["open", "high", "low", "close"]] *= 1.01
    from stock_analysis.core.bar_merge import merge_bars

    row["ingested_at"] = pd.Timestamp(LOADED_AT)
    world.repository.save_symbol_prices("AAA", merge_bars(bars, row), None)

    after = backtest(world)

    assert after.run.data_hash != before.run.data_hash
    assert after.run.result_hash != before.run.result_hash


def test_a_symbol_not_checked_after_the_last_load_is_skipped(world: BacktestWorld) -> None:
    world.mark_loaded(LOADED_AT + timedelta(hours=1))
    world.mark_checked(LOADED_AT + timedelta(hours=2), ["AAA"])

    outcome = backtest(world)

    assert outcome.run.status == "partial"
    assert "sa quality" in outcome.missing["BBB"]
    assert outcome.metrics["next_step"] is None
    assert "BBB" in outcome.metrics["next_step_reason"]
    assert "BBB" in outcome.metrics["warnings"][7]


def test_every_symbol_skipped_fails_without_opening_a_window(world: BacktestWorld) -> None:
    world.mark_loaded(LOADED_AT + timedelta(hours=1))

    with pytest.raises(StockAnalysisError, match="sa quality"):
        backtest(world, experiment_id="phase1", open_holdout=True)

    assert world.repository.list_holdout_usage() == []


def test_the_holdout_is_not_wasted_when_there_is_no_data_for_it(world: BacktestWorld) -> None:
    world.reload(
        backtest=yaml.safe_load(world.config_file.read_text(encoding="utf-8"))["backtest"]
        | {
            "test_windows": {
                "first": date(2020, 1, 1),
                "last": date(2020, 8, 31),
                "length_months": 1,
                "locked_from": date(2020, 6, 1),
            }
        }
    )
    register(world, "sau-du-lieu")

    with pytest.raises(ConfigError, match="chưa có dữ liệu"):
        backtest(world, experiment_id="sau-du-lieu", open_holdout=True)

    assert world.repository.list_holdout_usage() == []


@pytest.mark.parametrize(
    "request_fields",
    [
        {"open_holdout": True},
        {"experiment_id": "phase1", "open_holdout": True, "start": date(2020, 1, 1)},
        {"experiment_id": "khong-co"},
    ],
)
def test_a_refused_request_leaves_no_trace(
    world: BacktestWorld, request_fields: dict[str, object]
) -> None:
    with pytest.raises(ConfigError):
        backtest(world, **request_fields)

    assert world.repository.list_backtest_runs() == []
    assert world.repository.list_holdout_usage() == []


# --- Ablation (US5, lát B) ------------------------------------------------------------------


def ablate(world: BacktestWorld, **request: Any) -> BacktestOutcome:
    """Một lần chạy `--ablation`; `analyzers` (nếu có) chọn cả mô hình lẫn yêu cầu."""
    context = world.context()
    return run_backtest(
        context.backtest_setup(request.get("analyzers")),
        repository=context.repository,
        artifacts=context.artifact_store(),
        calendar=context.calendar,
        clock=context.clock,
        manual=context.manual_actions(),
        request=BacktestRequest(ablation=True, **request),
    )


@dataclass
class Ablated:
    world: BacktestWorld
    plain: BacktestOutcome
    outcome: BacktestOutcome


@pytest.fixture(scope="module")
def ablated(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Ablated]:
    """Một thế giới đã chạy lần thường rồi `--ablation`, dùng chung cho các test chỉ đọc."""
    found = create_backtest_world(tmp_path_factory.mktemp("ablation_usecase") / "world")
    register(found)
    plain = backtest(found, experiment_id="phase1")
    yield Ablated(found, plain, ablate(found, experiment_id="phase1"))
    found.repository.close()


def test_an_ablation_run_records_the_ablation_and_the_variant_specs(ablated: Ablated) -> None:
    metrics = ablated.outcome.metrics

    assert set(metrics["ablation"]["horizons"]) == {"h5", "h20"}
    assert metrics["ablation"]["m"] > 0
    specs = metrics["variant_specs"]
    assert ablated.outcome.run.model_spec_version in specs
    assert len(specs) == len(set(specs)) == 4  # đủ bộ và ba biến thể bỏ một phương pháp
    saved = ablated.world.repository.get_backtest_run(ablated.outcome.run.run_id)
    assert saved is not None
    assert saved.metrics["variant_specs"] == specs


def test_an_ablation_run_counts_every_variant_it_measured(ablated: Ablated) -> None:
    # Lần chạy thường trước đó đã đo đủ bộ; ablation thêm ba biến thể bỏ một phương pháp.
    assert ablated.plain.metrics["n_variants"] == 1
    assert ablated.outcome.metrics["n_variants"] == 4
    assert ablated.world.repository.count_variants("phase1") == (4, 4)


def test_an_ablation_run_writes_the_extra_files_next_to_the_report(ablated: Ablated) -> None:
    directory = Path(ablated.outcome.run.artifacts_path or "")

    assert "chỉ là đề xuất" in (directory / "ablation.md").read_text(encoding="utf-8")
    signals = pd.read_parquet(directory / "signals.parquet")
    assert {"analyzer_id", "fwd_return", "tags"} <= set(signals.columns)
    assert (directory / "forecasts.parquet").is_file()


def test_the_result_hash_does_not_change_when_ablation_is_added(ablated: Ablated) -> None:
    assert ablated.outcome.run.result_hash == ablated.plain.run.result_hash
    assert ablated.world.repository.list_holdout_usage() == []


def test_a_plain_run_has_no_ablation_keys_and_no_extra_files(world: BacktestWorld) -> None:
    outcome = backtest(world, experiment_id="phase1")
    directory = Path(outcome.run.artifacts_path or "")

    assert "ablation" not in outcome.metrics
    assert "variant_specs" not in outcome.metrics
    assert not (directory / "ablation.md").exists()
    assert not (directory / "signals.parquet").exists()


@pytest.mark.parametrize(
    "request_fields",
    [
        {},  # exploration
        {"experiment_id": "phase1", "open_holdout": True},
        {"experiment_id": "phase1", "analyzers": ("khong-co",)},
    ],
)
def test_a_refused_ablation_leaves_no_trace(
    world: BacktestWorld, request_fields: dict[str, Any]
) -> None:
    with pytest.raises(ConfigError):
        ablate(world, **request_fields)

    assert world.repository.list_backtest_runs() == []
    assert world.repository.list_holdout_usage() == []


# --- Tự học (US6, lát C) ---------------------------------------------------------------------

# Hai tháng dữ liệu chỉ đủ học khi các mức tối thiểu được hạ xuống.
SMALL_LEARNING = {
    "enabled": True,
    "refit_every": 1,
    "min_samples": 5,
    "min_effective_samples": 1,
    "noninferiority_window": 1,
    "calibration": {"method": "bias_temperature", "min_samples": 10},
}


def test_learning_adds_its_metrics_and_report_without_touching_the_result(
    tmp_path: Path, first: BacktestOutcome
) -> None:
    world = create_backtest_world(tmp_path / "learning")
    world.reload(learning=SMALL_LEARNING)
    register(world)

    outcome = backtest(world, experiment_id="phase1")

    learned = outcome.metrics["learning"]
    assert set(learned["horizons"]) == {"h5", "h20"}
    assert {step["outcome"] for step in learned["steps"]} & {"candidate", "rejected"}
    directory = Path(outcome.run.artifacts_path or "")
    report = (directory / "learning_report.md").read_text(encoding="utf-8")
    assert "backtest không có người duyệt" in report
    # Dự báo chính vẫn dùng trọng số cấu hình, nên `result_hash` giống lần chạy tắt tự học.
    assert outcome.run.result_hash == first.run.result_hash
    assert outcome.run.model_spec_version != first.run.model_spec_version
    assert outcome.run.windows == ALL_OPEN
    assert world.repository.list_holdout_usage() == []
    world.repository.close()


def test_without_learning_there_are_no_learning_keys_or_files(first: BacktestOutcome) -> None:
    assert "learning" not in first.metrics
    assert not (Path(first.run.artifacts_path or "") / "learning_report.md").exists()


def test_analyzers_without_ablation_are_refused(world: BacktestWorld) -> None:
    with pytest.raises(ConfigError, match="--ablation"):
        backtest(world, experiment_id="phase1", analyzers=("trend",))

    assert world.repository.list_backtest_runs() == []
