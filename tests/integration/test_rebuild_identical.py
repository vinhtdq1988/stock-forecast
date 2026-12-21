"""Xóa cơ sở dữ liệu, `reprocess` rồi `adjust`: mọi bảng giá giống hệt (US1-6)."""

import shutil
import sqlite3
from collections.abc import Callable
from datetime import date, datetime
from pathlib import Path
from typing import Any

from typer.testing import CliRunner, Result

from stock_analysis.cli.app import app
from tests.helpers.cafef_zip import build_zip

TABLES = {
    "daily_bars": "symbol, date",
    "source_adjusted_bars": "symbol, date",
    "index_bars": "index_code, date",
    "corporate_actions": "symbol, ex_date, type, seq",
    "adjusted_bars": "symbol, date",
    "adjustment_mismatches": "symbol, change_date, kind",
}


def sa(config: Path, *args: str) -> Result:
    return CliRunner().invoke(app, [*args, "--config", str(config)])


def ingest(config: Path, folder: Path, day: date) -> None:
    args = []
    for dataset in ("raw", "adjusted", "index"):
        args += ["--file", str(build_zip(dataset, day, folder))]
    result = sa(config, "ingest", *args)
    assert result.exit_code == 0, result.output


def snapshot(workdir: Path) -> dict[str, list[tuple[Any, ...]]]:
    database = sqlite3.connect(workdir / "db" / "stock_analysis.sqlite")
    try:
        return {
            table: database.execute(f"SELECT * FROM {table} ORDER BY {order}").fetchall()
            for table, order in TABLES.items()
        }
    finally:
        database.close()


def test_rebuilding_gives_the_same_price_tables(
    temp_config: Path,
    workdir: Path,
    tmp_path: Path,
    fixed_clock: Callable[[datetime], None],
) -> None:
    # Hai đợt nạp, để phiên quy đổi lấy từ file sớm nhất chứ không phải file mới nhất.
    fixed_clock(datetime(2024, 6, 28, 22))  # noqa: DTZ001 - giờ Việt Nam
    ingest(temp_config, tmp_path / "a", date(2024, 6, 28))
    assert sa(temp_config, "adjust").exit_code == 0
    fixed_clock(datetime(2026, 12, 18, 22))  # noqa: DTZ001 - giờ Việt Nam, đồng hồ giả
    ingest(temp_config, tmp_path / "b", date(2026, 12, 18))
    assert sa(temp_config, "adjust").exit_code == 0
    before = snapshot(workdir)
    derived = [row for row in before["daily_bars"] if row[1] == "2023-01-05"]
    assert len(derived) == 5
    shutil.rmtree(workdir / "db")
    fixed_clock(datetime(2027, 1, 15, 12))  # noqa: DTZ001 - dựng lại vào ngày khác

    assert sa(temp_config, "reprocess").exit_code == 0
    assert sa(temp_config, "adjust").exit_code == 0

    assert snapshot(workdir) == before
