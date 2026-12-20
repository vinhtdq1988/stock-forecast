"""`sa adjust` và `sa adjust --suggest` với dữ liệu mẫu."""

import json
import sqlite3
from collections.abc import Callable
from datetime import date, datetime
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner, Result

from stock_analysis.cli.app import app
from stock_analysis.reporting.disclaimer import ENGLISH, VIETNAMESE
from tests.helpers.cafef_zip import build_zip

EVERYTHING = date(2026, 12, 18)
SYMBOLS = ["MBB", "SSI", "STB", "VCB", "VNM"]


def sa(config: Path, *args: str) -> Result:
    return CliRunner().invoke(app, [*args, "--config", str(config)])


def sa_json(config: Path, *args: str) -> tuple[int, dict[str, Any]]:
    result = sa(config, *args, "--json")
    return result.exit_code, json.loads(result.stdout)


def rows(workdir: Path, query: str) -> list[tuple[Any, ...]]:
    database = sqlite3.connect(workdir / "db" / "stock_analysis.sqlite")
    try:
        return database.execute(query).fetchall()
    finally:
        database.close()


@pytest.fixture
def loaded(temp_config: Path, tmp_path: Path, fixed_clock: Callable[[datetime], None]) -> Path:
    fixed_clock(datetime(2026, 12, 18, 22))  # noqa: DTZ001 - giờ Việt Nam
    args = []
    for dataset in ("raw", "adjusted", "index"):
        args += ["--file", str(build_zip(dataset, EVERYTHING, tmp_path / "in"))]
    assert sa(temp_config, "ingest", *args).exit_code == 0
    return temp_config


def test_unverified_events_are_still_a_success(loaded: Path) -> None:
    code, payload = sa_json(loaded, "adjust")

    assert (code, payload["status"], payload["errors"]) == (0, "ok", [])
    items = {item["symbol"]: item for item in payload["items"]}
    assert sorted(items) == SYMBOLS
    for item in items.values():
        assert item["verified"] == 0
        assert item["unverified"] > 0


def test_adjusted_prices_match_cafef_on_the_continuous_range(loaded: Path, workdir: Path) -> None:
    assert sa(loaded, "adjust").exit_code == 0

    ((compared, worst),) = rows(
        workdir,
        "SELECT count(*), max(abs(a.close / s.close - 1)) FROM adjusted_bars a "
        "JOIN source_adjusted_bars s ON s.symbol = a.symbol AND s.date = a.date "
        "WHERE a.date BETWEEN '2023-01-03' AND '2024-06-28'",
    )

    assert compared > 1500
    assert worst <= 0.0001


def test_report_is_in_the_expected_place_with_the_required_text(
    loaded: Path, workdir: Path
) -> None:
    _, payload = sa_json(loaded, "adjust")

    path = workdir / "artifacts" / "reports" / "adjustment" / f"{payload['run_id']}.md"
    text = path.read_text(encoding="utf-8")

    assert VIETNAMESE in text
    assert ENGLISH in text
    assert "dữ liệu chưa đối chiếu với nguồn độc lập" in text.lower()


def test_human_output_counts_verified_and_unverified_events(loaded: Path) -> None:
    result = sa(loaded, "adjust", "--symbols", "STB")

    assert result.exit_code == 0, result.output
    assert "đã xác minh 0" in result.stdout
    assert "chưa xác minh" in result.stdout
    assert "reports" in result.stdout


def test_a_declared_event_with_a_reference_counts_as_verified(loaded: Path, workdir: Path) -> None:
    actions = workdir / "actions.yaml"
    actions.write_text(
        "- {symbol: MBB, ex_date: 2021-07-12, type: stock_dividend, ratio: 0.35,"
        " source_ref: HOSE}\n",
        encoding="utf-8",
    )
    text = loaded.read_text(encoding="utf-8")
    loaded.write_text(
        text + f"corporate_actions:\n  file: {actions.as_posix()}\n", encoding="utf-8"
    )

    _, payload = sa_json(loaded, "adjust", "--symbols", "MBB")

    assert payload["items"][0]["verified"] == 1


def test_suggest_lists_77_days_and_writes_nothing(loaded: Path, workdir: Path) -> None:
    before = rows(workdir, "SELECT count(*) FROM pipeline_runs")

    code, payload = sa_json(loaded, "adjust", "--suggest")

    assert code == 0
    assert len(payload["items"]) == 77
    assert {"symbol", "ex_date", "types", "factor"} <= set(payload["items"][0])
    assert rows(workdir, "SELECT count(*) FROM pipeline_runs") == before
    assert rows(workdir, "SELECT count(*) FROM corporate_actions") == [(0,)]
    assert rows(workdir, "SELECT count(*) FROM adjusted_bars") == [(0,)]
    assert not (workdir / "artifacts" / "reports").exists()


def test_suggest_for_people_ends_with_the_count(loaded: Path) -> None:
    result = sa(loaded, "adjust", "--suggest", "--symbols", "STB")

    assert result.exit_code == 0, result.output
    assert "1 ngày chưa xác minh" in result.stdout


def test_wrong_symbol_exits_with_2(loaded: Path) -> None:
    assert sa(loaded, "adjust", "--symbols", "ZZZ").exit_code == 2


def test_a_broken_actions_file_exits_with_2(loaded: Path, workdir: Path) -> None:
    actions = workdir / "actions.yaml"
    actions.write_text("- [\n", encoding="utf-8")
    text = loaded.read_text(encoding="utf-8")
    loaded.write_text(
        text + f"corporate_actions:\n  file: {actions.as_posix()}\n", encoding="utf-8"
    )

    result = sa(loaded, "adjust")

    assert result.exit_code == 2
    assert "actions.yaml" in result.output
