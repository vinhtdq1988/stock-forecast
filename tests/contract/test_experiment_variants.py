"""Đếm biến thể (FR-030): hợp `model_spec_version` và `metrics.variant_specs` của mọi lần chạy."""

import uuid
from datetime import UTC, datetime
from typing import Any

from stock_analysis.adapters.storage.sqlite.repository import SqliteRepository
from stock_analysis.core.models import EXPLORATION, BacktestRun, ConfigVersion, Experiment

NOW = datetime(2026, 12, 20, 15, 0, tzinfo=UTC)


def prepare(repository: SqliteRepository) -> None:
    repository.save_config_version(
        ConfigVersion(
            config_version="cfg000000001",
            model_spec_version="spec00000001",
            snapshot={},
            first_seen_at=NOW,
        )
    )
    repository.create_experiment(
        Experiment(
            experiment_id="a",
            registered_at=NOW,
            hypothesis="h5 tốt hơn đoán mò",
            success_criteria="theo quy tắc quyết định",
            data_region=("2017H1", "2017H2"),
            registered_thresholds={"aggregator.p_min": 0.4, "backtest.seed": 1},
        )
    )


def save(repository: SqliteRepository, experiment_id: str, spec: str, **metrics: Any) -> None:
    repository.save_backtest_run(
        BacktestRun(
            run_id=str(uuid.uuid4()),
            experiment_id=experiment_id,
            config_version="cfg000000001",
            model_spec_version=spec,
            code_version="abc123",
            seed=1,
            data_hash="d" * 64,
            raw_files_until=NOW,
            period="2017-01-01..2017-12-31",
            windows=("2017H1", "2017H2"),
            status="ok",
            result_hash="r" * 64,
            metrics={"next_step": None, "horizons": {"h5": {"n": 3}}, **metrics},
            artifacts_path="data/artifacts/backtests/x",
            created_at=NOW,
        )
    )


def test_variants_are_the_union_of_the_spec_and_the_measured_specs(
    repository: SqliteRepository,
) -> None:
    prepare(repository)
    save(repository, "a", "s1")
    save(repository, "a", "s1", variant_specs=["s1", "s2", "s3"])
    save(repository, EXPLORATION, "s9", variant_specs=["s9", "s4"])

    assert repository.count_variants("a") == (3, 5)
    assert repository.count_variants(EXPLORATION) == (2, 5)


def test_the_same_variant_measured_twice_is_counted_once(repository: SqliteRepository) -> None:
    prepare(repository)
    save(repository, "a", "s1", variant_specs=["s1", "s2"])
    save(repository, "a", "s2", variant_specs=["s2", "s1"])

    assert repository.count_variants("a") == (2, 2)


def test_adding_does_not_count_a_variant_already_measured(repository: SqliteRepository) -> None:
    prepare(repository)
    save(repository, "a", "s1", variant_specs=["s1", "s2"])
    save(repository, EXPLORATION, "s7")

    assert repository.count_variants("a", adding=["s2", "s5", "s6"]) == (4, 5)
    assert repository.count_variants("a", adding=["s1", "s2"]) == (2, 3)
    # Một mã đơn lẻ vẫn dùng được như trước.
    assert repository.count_variants("a", adding="s9") == (3, 4)
