"""Sổ thí nghiệm: thí nghiệm, lần backtest và lần mở cửa sổ khóa."""

import sqlite3
import uuid
from datetime import UTC, datetime

import pytest

from stock_analysis.adapters.storage.sqlite.repository import SqliteRepository
from stock_analysis.core.models import (
    EXPLORATION,
    BacktestRun,
    ConfigVersion,
    Experiment,
    HoldoutUsage,
)

NOW = datetime(2026, 12, 20, 15, 0, tzinfo=UTC)


def experiment(name: str) -> Experiment:
    return Experiment(
        experiment_id=name,
        registered_at=NOW,
        hypothesis="h5 tốt hơn đoán mò",
        success_criteria="theo quy tắc quyết định",
        data_region=("2017H1", "2017H2"),
        registered_thresholds={"aggregator.p_min": 0.4, "backtest.seed": 1},
    )


def backtest_run(experiment_id: str, spec: str, *, run_id: str | None = None) -> BacktestRun:
    return BacktestRun(
        run_id=run_id or str(uuid.uuid4()),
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
        metrics={"next_step": None, "horizons": {"h5": {"n": 3}}},
        artifacts_path="data/artifacts/backtests/x",
        created_at=NOW,
    )


def prepare(repository: SqliteRepository) -> None:
    repository.save_config_version(
        ConfigVersion(
            config_version="cfg000000001",
            model_spec_version="spec00000001",
            snapshot={},
            first_seen_at=NOW,
        )
    )


def usage(window: str, experiment_id: str) -> HoldoutUsage:
    return HoldoutUsage(
        window_id=window,
        experiment_id=experiment_id,
        run_id=str(uuid.uuid4()),
        config_version="cfg000000001",
        opened_at=NOW,
    )


def test_exploration_exists_from_the_start(repository: SqliteRepository) -> None:
    [found] = repository.list_experiments()

    assert found.experiment_id == EXPLORATION
    assert found.status == "registered"
    assert found.data_region == ()
    assert found.registered_thresholds is None
    assert repository.get_experiment(EXPLORATION) == found
    assert repository.get_experiment("khong-co") is None


def test_an_experiment_is_read_back_unchanged(repository: SqliteRepository) -> None:
    saved = experiment("a")

    repository.create_experiment(saved)

    assert repository.get_experiment("a") == saved


def test_the_registered_spec_is_read_back_and_cannot_be_changed(
    repository: SqliteRepository,
) -> None:
    saved = experiment("a").model_copy(update={"registered_spec": "abc123abc123"})
    repository.create_experiment(saved)

    assert repository.get_experiment("a") == saved
    repository.update_experiment(saved.model_copy(update={"registered_spec": "khác"}))
    found = repository.get_experiment("a")
    assert found is not None
    assert found.registered_spec == "abc123abc123"


def test_an_existing_id_is_not_overwritten(repository: SqliteRepository) -> None:
    repository.create_experiment(experiment("a"))

    with pytest.raises(sqlite3.DatabaseError):
        repository.create_experiment(experiment("a").model_copy(update={"hypothesis": "khác"}))

    found = repository.get_experiment("a")
    assert found is not None
    assert found.hypothesis == "h5 tốt hơn đoán mò"


def test_status_and_text_can_be_updated_but_thresholds_cannot(
    repository: SqliteRepository,
) -> None:
    repository.create_experiment(experiment("a"))

    changed = experiment("a").model_copy(update={"hypothesis": "mới", "status": "locked"})
    repository.update_experiment(changed)

    assert repository.get_experiment("a") == changed
    with pytest.raises(sqlite3.DatabaseError, match="Ngưỡng"):
        repository.connection.execute(
            "UPDATE experiments SET registered_thresholds = '{}' WHERE experiment_id = 'a'"
        )
    with pytest.raises(sqlite3.DatabaseError, match="khóa"):
        repository.update_experiment(changed.model_copy(update={"hypothesis": "mới nữa"}))


def test_a_backtest_run_is_read_back_unchanged(repository: SqliteRepository) -> None:
    prepare(repository)
    saved = backtest_run(EXPLORATION, "spec-a")

    repository.save_backtest_run(saved)

    assert repository.get_backtest_run(saved.run_id) == saved
    assert repository.list_backtest_runs(experiment_id=EXPLORATION) == [saved]
    assert repository.list_backtest_runs(experiment_id="khac") == []
    assert repository.get_backtest_run(str(uuid.uuid4())) is None


def test_variants_are_distinct_model_versions_per_experiment_and_project(
    repository: SqliteRepository,
) -> None:
    prepare(repository)
    repository.create_experiment(experiment("a"))
    for name, spec in [("a", "s1"), ("a", "s1"), ("a", "s2"), (EXPLORATION, "s2")]:
        repository.save_backtest_run(backtest_run(name, spec))
    repository.save_backtest_run(backtest_run(EXPLORATION, "s3"))

    assert repository.count_variants("a") == (2, 3)
    assert repository.count_variants(EXPLORATION) == (2, 3)
    # Lần chạy đang làm chưa được lưu vẫn được đếm.
    assert repository.count_variants("a", adding="s9") == (3, 4)
    assert repository.count_variants("a", adding="s1") == (2, 3)


def test_a_locked_window_is_opened_only_once(repository: SqliteRepository) -> None:
    prepare(repository)
    repository.create_experiment(experiment("a"))

    first = repository.record_holdout(usage("2025H1", "a"))

    with pytest.raises(sqlite3.DatabaseError):
        repository.record_holdout(usage("2025H1", EXPLORATION))
    assert first.usage_id is not None
    assert repository.list_holdout_usage() == [first]


@pytest.mark.parametrize("table", ["holdout_usage", "backtest_runs"])
@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE {table} SET rowid = rowid",
        "DELETE FROM {table}",
        "INSERT OR REPLACE INTO {table} SELECT * FROM {table}",
    ],
)
def test_evidence_cannot_be_changed_or_deleted(
    repository: SqliteRepository, table: str, statement: str
) -> None:
    prepare(repository)
    repository.record_holdout(usage("2025H1", EXPLORATION))
    repository.save_backtest_run(backtest_run(EXPLORATION, "s1"))

    with pytest.raises(sqlite3.DatabaseError, match="không được"):
        repository.connection.execute(statement.format(table=table))
