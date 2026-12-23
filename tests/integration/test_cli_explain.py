"""`sa explain --backfill`: bù giải thích cho dự báo có từ trước (FR-012)."""

import json
from collections.abc import Callable
from datetime import date, datetime
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner, Result

from stock_analysis.adapters.storage.sqlite.repository import SqliteRepository
from stock_analysis.cli.app import app
from stock_analysis.reporting.disclaimer import ENGLISH, VIETNAMESE
from tests.helpers.cafef_zip import build_zip

DATE = ["--date", "2024-06-28"]


def sa(config: Path, *args: str) -> Result:
    return CliRunner().invoke(app, [*args, "--config", str(config)])


def sa_json(config: Path, *args: str) -> tuple[int, dict[str, Any]]:
    result = sa(config, *args, "--json")
    return result.exit_code, json.loads(result.stdout)


@pytest.fixture
def analyzed(temp_config: Path, tmp_path: Path, fixed_clock: Callable[[datetime], None]) -> Path:
    fixed_clock(datetime(2026, 12, 18, 22))  # noqa: DTZ001 - giờ Việt Nam
    args = []
    for dataset in ("raw", "adjusted", "index"):
        args += ["--file", str(build_zip(dataset, date(2026, 12, 18), tmp_path / "in"))]
    assert sa(temp_config, "ingest", *args).exit_code == 0
    assert sa(temp_config, "quality").exit_code == 0
    assert sa(temp_config, "adjust").exit_code == 0
    assert sa(temp_config, "analyze", *DATE).exit_code == 0
    return temp_config


def add_old_forecasts(workdir: Path) -> int:
    """Thêm bản sao dự báo không có giải thích, như dự báo lưu từ trước lát A."""
    repository = SqliteRepository(workdir / "db" / "stock_analysis.sqlite")
    try:
        originals = repository.load_forecasts()
        copies = [
            item.model_copy(update={"forecast_id": f"old-{index}"})
            for index, item in enumerate(originals)
        ]
        repository.save_forecasts(originals[0].run_id or "", [], copies)
        return len(copies)
    finally:
        repository.close()


def test_backfill_adds_both_languages_and_reports_counts(analyzed: Path, workdir: Path) -> None:
    old = add_old_forecasts(workdir)

    code, payload = sa_json(analyzed, "explain", "--backfill")

    assert (code, payload["status"], payload["errors"]) == (0, "ok", [])
    [item] = payload["items"]
    assert item["forecasts_filled"] == old
    assert item["explanations_added"] == old * 2
    assert payload["run_id"]
    assert payload["disclaimer"] == {"vi": VIETNAMESE, "en": ENGLISH}


def test_backfill_a_second_time_adds_nothing(analyzed: Path, workdir: Path) -> None:
    add_old_forecasts(workdir)
    assert sa(analyzed, "explain", "--backfill").exit_code == 0

    code, payload = sa_json(analyzed, "explain", "--backfill")

    assert code == 0
    [item] = payload["items"]
    assert (item["forecasts_filled"], item["explanations_added"]) == (0, 0)


def test_backfill_can_be_limited_to_some_symbols(analyzed: Path, workdir: Path) -> None:
    add_old_forecasts(workdir)

    _, payload = sa_json(analyzed, "explain", "--backfill", "--symbols", "mbb")

    [item] = payload["items"]
    assert item["forecasts_filled"] == 2  # MBB có hai khung


def test_the_screen_says_what_was_added_and_carries_the_disclaimer(
    analyzed: Path, workdir: Path
) -> None:
    add_old_forecasts(workdir)

    result = sa(analyzed, "explain", "--backfill")

    assert result.exit_code == 0
    assert VIETNAMESE in result.stdout
    assert ENGLISH in result.stdout
    assert "run_id:" in result.stdout
    assert "xác suất" not in result.stdout


def test_without_backfill_the_command_is_a_usage_error(analyzed: Path) -> None:
    code, payload = sa_json(analyzed, "explain")

    assert code == 2
    assert payload["status"] == "failed"
    assert "--backfill" in payload["errors"][0]["message"]


def test_an_invalid_configuration_exits_with_2(temp_config: Path, tmp_path: Path) -> None:
    result = sa(tmp_path / "missing.yaml", "explain", "--backfill")

    assert result.exit_code == 2
