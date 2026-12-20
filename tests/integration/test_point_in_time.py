"""Dữ liệu sau ngày *t* không làm đổi kết quả của ngày *t* (FR-005, SC-004)."""

import json
import sqlite3
from collections.abc import Callable
from datetime import date, datetime
from pathlib import Path
from typing import Any

from typer.testing import CliRunner

from stock_analysis.cli.app import app
from tests.helpers.cafef_zip import build_zip

T = "2024-03-29"


def sa(config: Path, *args: str) -> str:
    result = CliRunner().invoke(app, [*args, "--config", str(config)])
    assert result.exit_code == 0, result.output
    return result.stdout


def query(workdir: Path, statement: str) -> list[tuple[Any, ...]]:
    database = sqlite3.connect(workdir / "db" / "stock_analysis.sqlite")
    try:
        with database:
            return database.execute(statement).fetchall()
    finally:
        database.close()


def stored(workdir: Path, run_id: str) -> tuple[list[Any], list[Any]]:
    """Dự báo và tín hiệu của một lần chạy, bỏ các cột định danh và thời điểm."""
    forecasts = query(
        workdir,
        "SELECT symbol, horizon, p_up, p_side, p_down, label, uncertain, confidence, agreement, "
        "key_levels, contributions, label_rule, ref_close, data_cutoff, input_hash "
        f"FROM forecasts WHERE run_id = '{run_id}' ORDER BY symbol, horizon",
    )
    signals = query(
        workdir,
        "SELECT symbol, analyzer_id, horizon, direction, strength, confidence, rationale, "
        f"metadata FROM signals WHERE run_id = '{run_id}' ORDER BY symbol, analyzer_id, horizon",
    )
    return forecasts, signals


def test_later_prices_and_events_change_nothing(
    temp_config: Path,
    workdir: Path,
    tmp_path: Path,
    fixed_clock: Callable[[datetime], None],
) -> None:
    fixed_clock(datetime(2026, 12, 18, 22))  # noqa: DTZ001 - giờ Việt Nam
    args = []
    for dataset in ("raw", "adjusted", "index"):
        args += ["--file", str(build_zip(dataset, date(2026, 12, 18), tmp_path / "in"))]
    sa(temp_config, "ingest", *args)
    sa(temp_config, "quality")
    sa(temp_config, "adjust")
    first = json.loads(sa(temp_config, "analyze", "--date", T, "--json"))

    query(workdir, f"UPDATE daily_bars SET close = close * 3, high = high * 3 WHERE date > '{T}'")
    query(workdir, f"UPDATE index_bars SET close = close * 3 WHERE date > '{T}'")
    query(
        workdir,
        "INSERT INTO corporate_actions (symbol, ex_date, type, seq, amount, source, verified) "
        "VALUES ('MBB', '2024-05-02', 'cash_dividend', 9, 5000, 'manual', 0)",
    )
    second = json.loads(sa(temp_config, "analyze", "--date", T, "--json"))

    before, after = stored(workdir, first["run_id"]), stored(workdir, second["run_id"])
    assert (len(before[0]), len(before[1])) == (10, 30)
    assert before == after
