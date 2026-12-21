"""`sa reprocess`: dựng lại cơ sở dữ liệu từ kho thô, không gọi mạng."""

import json
import shutil
import sqlite3
from collections.abc import Callable
from datetime import date, datetime
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner, Result

from stock_analysis.cli.app import app
from stock_analysis.core.models import Dataset
from tests.helpers.cafef_zip import FIXTURES_DIR, build_zip

SESSION = date(2024, 6, 28)
DATASETS: tuple[Dataset, ...] = ("raw", "adjusted", "index")
TABLES = {
    "daily_bars": "symbol, date",
    "daily_bars_history": "symbol, date, replaced_by_file_id",
    "source_adjusted_bars": "symbol, date",
    "index_bars": "index_code, date",
    "instruments": "symbol",
}

pytestmark = pytest.mark.usefixtures("fixed_clock")


def sa(config: Path, *args: str) -> Result:
    return CliRunner().invoke(app, [*args, "--config", str(config)])


def ingest(config: Path, folder: Path, day: date = SESSION, fixtures: Path = FIXTURES_DIR) -> int:
    args = []
    for dataset in DATASETS:
        args += ["--file", str(build_zip(dataset, day, folder, fixtures_dir=fixtures))]
    return sa(config, "ingest", *args).exit_code


def snapshot(workdir: Path) -> dict[str, list[tuple[Any, ...]]]:
    database = sqlite3.connect(workdir / "db" / "stock_analysis.sqlite")
    try:
        result = {}
        for table, order in TABLES.items():
            names = [r[1] for r in database.execute(f"PRAGMA table_info({table})")]
            columns = ", ".join(n for n in names if n != "history_id")
            query = f"SELECT {columns} FROM {table} ORDER BY {order}"
            result[table] = database.execute(query).fetchall()
        return result
    finally:
        database.close()


def delete_database(workdir: Path) -> None:
    shutil.rmtree(workdir / "db")


def test_rebuild_gives_identical_tables(
    temp_config: Path,
    workdir: Path,
    tmp_path: Path,
    fixed_clock: Callable[[datetime], None],
) -> None:
    assert ingest(temp_config, tmp_path / "a", date(2024, 6, 27)) == 0
    fixtures = tmp_path / "fixtures"
    shutil.copytree(FIXTURES_DIR, fixtures)
    text = (fixtures / "raw.csv").read_text(encoding="utf-8-sig")
    start = text.index("VCB,20240627,")
    end = text.index("\n", start)
    (fixtures / "raw.csv").write_text(
        text[:start] + "VCB,20240627,1,1,1,1,1" + text[end:], encoding="utf-8-sig"
    )
    fixed_clock(datetime(2024, 6, 28, 23))  # noqa: DTZ001 - giờ Việt Nam, đồng hồ giả
    assert ingest(temp_config, tmp_path / "b", fixtures=fixtures) == 0
    before = snapshot(workdir)
    assert len(before["daily_bars_history"]) == 1
    delete_database(workdir)
    fixed_clock(datetime(2026, 1, 5, 12))  # noqa: DTZ001 - dựng lại vào ngày khác

    result = sa(temp_config, "reprocess")

    assert result.exit_code == 0, result.output
    assert snapshot(workdir) == before


def test_running_again_adds_nothing(temp_config: Path, workdir: Path, tmp_path: Path) -> None:
    ingest(temp_config, tmp_path / "in")
    sa(temp_config, "reprocess")
    before = snapshot(workdir)

    result = sa(temp_config, "reprocess", "--json")

    payload = json.loads(result.stdout)
    assert result.exit_code == 0
    assert {(i["inserted"], i["updated"]) for i in payload["items"]} == {(0, 0)}
    assert snapshot(workdir) == before


def test_one_failing_symbol_keeps_the_other_four(
    temp_config: Path, workdir: Path, tmp_path: Path
) -> None:
    fixtures = tmp_path / "fixtures"
    shutil.copytree(FIXTURES_DIR, fixtures)
    text = (fixtures / "raw.csv").read_text(encoding="utf-8-sig")
    (fixtures / "raw.csv").write_text(
        text.replace("VCB,20240628,", "VCB,20240628,x", 1), encoding="utf-8-sig"
    )
    assert ingest(temp_config, tmp_path / "in", fixtures=fixtures) == 1
    delete_database(workdir)

    result = sa(temp_config, "reprocess", "--json")

    payload = json.loads(result.stdout)
    assert result.exit_code == 1
    assert {e["symbol"] for e in payload["errors"]} == {"VCB"}
    symbols = {row[0] for row in snapshot(workdir)["daily_bars"]}
    assert symbols == {"MBB", "SSI", "STB", "VNM"}


def test_price_rejected_before_cutoff_stays_rejected(
    temp_config: Path,
    workdir: Path,
    tmp_path: Path,
    fixed_clock: Callable[[datetime], None],
) -> None:
    fixed_clock(datetime(2024, 6, 28, 10))  # noqa: DTZ001 - giờ Việt Nam, đồng hồ giả
    ingest(temp_config, tmp_path / "in")
    before = snapshot(workdir)
    assert max(row[1] for row in before["daily_bars"]) == "2024-06-27"
    delete_database(workdir)
    fixed_clock(datetime(2024, 7, 5, 22))  # noqa: DTZ001 - giờ Việt Nam, đồng hồ giả

    assert sa(temp_config, "reprocess").exit_code == 0

    assert snapshot(workdir) == before


def test_each_symbol_is_logged_with_the_reprocess_step(
    temp_config: Path, workdir: Path, tmp_path: Path
) -> None:
    ingest(temp_config, tmp_path / "in")
    sa(temp_config, "reprocess")

    database = sqlite3.connect(workdir / "db" / "stock_analysis.sqlite")
    logged = database.execute(
        "SELECT symbol, status FROM pipeline_runs WHERE step = 'reprocess' ORDER BY symbol"
    ).fetchall()
    database.close()

    assert logged == [(s, "ok") for s in ("MBB", "SSI", "STB", "VCB", "VNINDEX", "VNM")]


def test_nothing_stored_is_not_an_error(temp_config: Path) -> None:
    result = sa(temp_config, "reprocess")

    assert result.exit_code == 0
    assert "không có file" in result.output


def test_unknown_source_is_refused(temp_config: Path) -> None:
    result = sa(temp_config, "reprocess", "--source", "nope")

    assert result.exit_code == 2
