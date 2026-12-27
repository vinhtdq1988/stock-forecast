"""Lần mô phỏng: migration `0016`, chỉ thêm không sửa, đếm biến thể và file kết quả."""

import shutil
import sqlite3
import uuid
from collections.abc import Iterator
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import pandas as pd
import pytest

from stock_analysis.adapters.storage.artifacts import FileArtifactStore
from stock_analysis.adapters.storage.sqlite import migrator
from stock_analysis.adapters.storage.sqlite.connection import connect
from stock_analysis.adapters.storage.sqlite.repository import SqliteRepository
from stock_analysis.core.models import SimulationRun
from tests.contract.test_experiment_variants import prepare, save
from tests.contract.test_migrator_0011 import INSERTS, KEPT, rows, seed
from tests.contract.test_migrator_0012 import EXPERIMENT, NEW_ROWS, schema
from tests.contract.test_migrator_0015 import TABLES as EXTRA_ROWS

NOW = datetime(2026, 12, 26, 9, tzinfo=UTC)
COSTS = ("low", "mid", "high")


def one(backtest: str, variant: str, cost: str, run_id: str, **changes: Any) -> SimulationRun:
    return SimulationRun.model_validate(
        {
            "run_id": run_id,
            "variant": variant,
            "cost_level": cost,
            "experiment_id": "a",
            "backtest_run_id": backtest,
            "rule_hash": f"rule-{variant}",
            "trading_rules_hash": "t" * 64,
            "data_hash": "d" * 64,
            "result_hash": "r" * 64,
            "period": "2017-01-01..2017-12-31",
            "metrics": {"annual_return": 0.1, "ghi chú": None},
            "artifacts_path": "data/simulation/artifacts/simulations/x",
            "code_version": "abc123",
            "created_at": NOW,
            **changes,
        }
    )


def batch(backtest: str, *variants: str) -> list[SimulationRun]:
    run_id = str(uuid.uuid4())
    return [one(backtest, variant, cost, run_id) for variant in variants for cost in COSTS]


@pytest.fixture
def backtest(repository: SqliteRepository) -> str:
    """Kho đã có thí nghiệm “a” và một lần backtest của nó."""
    prepare(repository)
    save(repository, "a", "s1")
    return repository.list_backtest_runs()[0].run_id


@pytest.fixture
def old(tmp_path: Path) -> Iterator[sqlite3.Connection]:
    """Kho ở bản 15 có đủ dữ liệu."""
    directory = tmp_path / "migrations_v15"
    directory.mkdir()
    for path in migrator.MIGRATIONS_DIR.glob("*.sql"):
        if int(path.name[:4]) <= 15:
            shutil.copy(path, directory / path.name)
    connection = connect(tmp_path / "db" / "test.db")
    assert migrator.migrate(connection, directory) == 15
    seed(connection)
    for statement in (*INSERTS.values(), EXPERIMENT, *NEW_ROWS.values(), *EXTRA_ROWS.values()):
        connection.execute(statement)
    yield connection
    connection.close()


def test_upgrading_from_version_15_only_adds_one_table(
    old: sqlite3.Connection, tmp_path: Path
) -> None:
    # Dừng ở đúng bản 16, để migration thêm sau này không làm test này đỏ.
    directory = tmp_path / "migrations_v15"
    shutil.copy(migrator.MIGRATIONS_DIR / "0016_simulations.sql", directory)
    kept = [*KEPT, *INSERTS, *NEW_ROWS, *EXTRA_ROWS]
    before = {name: rows(old, name) for name in kept}
    objects = {kind: set(schema(old, kind)) for kind in ("table", "view", "trigger", "index")}

    assert migrator.migrate(old, directory) == 16

    assert {name: rows(old, name) for name in kept} == before
    assert set(schema(old, "table")) - objects["table"] == {"simulation_runs"}
    for kind, names in objects.items():
        assert names <= set(schema(old, kind))
    assert old.execute("PRAGMA foreign_key_check").fetchall() == []


def test_runs_come_back_complete_and_in_order(repository: SqliteRepository, backtest: str) -> None:
    first, second = batch(backtest, "main"), batch(backtest, "main", "no_risk")

    repository.save_simulation_runs(first)
    repository.save_simulation_runs(second)

    assert repository.load_simulation_runs() == [*first, *second]
    assert repository.load_simulation_runs(run_id=second[0].run_id) == second
    assert repository.load_simulation_runs(run_id="khong-co") == []


def test_a_failed_batch_saves_nothing(repository: SqliteRepository, backtest: str) -> None:
    runs = batch(backtest, "main")

    with pytest.raises(sqlite3.IntegrityError):
        repository.save_simulation_runs([*runs, runs[0]])
    with pytest.raises(sqlite3.IntegrityError):
        repository.save_simulation_runs(batch("khong-co", "main"))

    assert repository.load_simulation_runs() == []


def test_a_stored_run_cannot_be_changed_deleted_or_replaced(
    repository: SqliteRepository, backtest: str
) -> None:
    runs = batch(backtest, "main")
    repository.save_simulation_runs(runs)

    for statement in (
        "UPDATE simulation_runs SET result_hash = 'x'",
        "DELETE FROM simulation_runs",
        "INSERT OR REPLACE INTO simulation_runs SELECT * FROM simulation_runs",
    ):
        with pytest.raises(sqlite3.IntegrityError):
            repository.connection.execute(statement)

    assert repository.load_simulation_runs() == runs


def test_a_new_rule_set_counts_once_whatever_the_cost_levels(
    repository: SqliteRepository, backtest: str
) -> None:
    assert repository.count_variants("a") == (1, 1)

    repository.save_simulation_runs(batch(backtest, "main"))
    assert repository.count_variants("a") == (2, 2)

    repository.save_simulation_runs(batch(backtest, "main"))
    assert repository.count_variants("a") == (2, 2)

    repository.save_simulation_runs(batch(backtest, "main", "no_risk"))
    assert repository.count_variants("a") == (3, 3)
    assert repository.count_variants("a", adding=["rule-main", "rule-new"]) == (4, 4)


# --- file kết quả ---------------------------------------------------------------------------------


def tables() -> dict[str, pd.DataFrame]:
    return {
        "orders": pd.DataFrame({"day": [date(2024, 1, 2)], "symbol": ["AAA"], "shares": [100.0]}),
        "equity": pd.DataFrame({"day": [date(2024, 1, 2)], "equity": [1e9]}),
    }


def test_result_files_are_saved_once_and_read_back(tmp_path: Path) -> None:
    store = FileArtifactStore(tmp_path)

    path = store.save_simulation(
        "r1", tables=tables(), summary={"a": 1}, reports={"report.md": "báo cáo\n"}
    )

    assert Path(path) == store.simulation_dir("r1") == tmp_path / "simulations" / "r1"
    assert store.load_simulation_summary("r1") == {"a": 1}
    assert store.load_simulation_table("r1", "equity")["equity"].tolist() == [1e9]
    assert (Path(path) / "orders.parquet").is_file()
    assert (Path(path) / "report.md").read_text(encoding="utf-8") == "báo cáo\n"
    with pytest.raises(FileExistsError):
        store.save_simulation("r1", tables=tables(), summary={"a": 2}, reports={})
    assert store.load_simulation_summary("r1") == {"a": 1}


def test_a_failed_write_leaves_nothing_behind(tmp_path: Path) -> None:
    store = FileArtifactStore(tmp_path)

    with pytest.raises(ValueError, match="JSON"):
        store.save_simulation("r1", tables=tables(), summary={"a": float("nan")}, reports={})

    assert list((tmp_path / "simulations").iterdir()) == []
    assert store.load_simulation_summary("r1") is None
