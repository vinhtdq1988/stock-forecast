"""`sa report --type daily|backtest|weekly|review --date --format md|html --lang vi|en` (FR-013)."""

import json
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner, Result

from stock_analysis.adapters.storage.sqlite.repository import SqliteRepository
from stock_analysis.cli.app import app
from stock_analysis.reporting.disclaimer import ENGLISH, VIETNAMESE
from tests.helpers.clock import FakeClock
from tests.helpers.report_world import GENERATED_AT, PREVIOUS, SESSION, default_forecasts, store


def sa(config: Path, *args: str) -> Result:
    return CliRunner().invoke(app, [*args, "--config", str(config)])


def sa_json(config: Path, *args: str) -> tuple[int, dict[str, Any]]:
    result = sa(config, *args, "--json")
    return result.exit_code, json.loads(result.stdout)


@pytest.fixture
def stored(
    temp_config: Path, workdir: Path, fixed_clock: Callable[[datetime], None], clock: FakeClock
) -> Path:
    """Cơ sở dữ liệu của lệnh đã có dự báo (kèm giải thích) của phiên 28/06/2024."""
    fixed_clock(GENERATED_AT)
    database = workdir / "db" / "stock_analysis.sqlite"
    database.parent.mkdir(parents=True)
    repository = SqliteRepository(database)
    try:
        repository.migrate()
        store(repository, default_forecasts())
    finally:
        repository.close()
    return temp_config


def test_the_daily_report_is_the_default_and_uses_the_latest_session(stored: Path) -> None:
    result = sa(stored, "report")

    assert result.exit_code == 0, result.output
    assert str(SESSION) in result.stdout
    assert VIETNAMESE in result.stdout
    assert ENGLISH in result.stdout
    assert "MBB" in result.stdout


def test_the_language_follows_the_config_unless_asked(stored: Path) -> None:
    _, vietnamese = sa_json(stored, "report", "--lang", "vi")
    _, english = sa_json(stored, "report", "--lang", "en")

    assert [item["lang"] for item in vietnamese["items"] + english["items"]] == ["vi", "en"]
    assert vietnamese["items"][0] != english["items"][0]
    assert sa_json(stored, "report")[1]["items"][0]["lang"] == "vi"


def test_the_html_format_is_a_full_page_with_the_disclaimer(stored: Path) -> None:
    result = sa(stored, "report", "--format", "html", "--lang", "en")

    assert result.exit_code == 0, result.output
    assert '<html lang="en">' in result.stdout
    assert 'name="viewport"' in result.stdout
    assert ENGLISH in result.stdout


def test_a_given_date_picks_that_session(stored: Path) -> None:
    code, payload = sa_json(stored, "report", "--date", PREVIOUS.isoformat())

    assert code == 0
    assert payload["items"][0]["date"] == PREVIOUS.isoformat()
    assert payload["disclaimer"]["vi"]


def test_a_report_already_written_by_the_step_is_printed_as_it_is(
    stored: Path, workdir: Path
) -> None:
    folder = workdir / "artifacts" / "reports" / "daily" / SESSION.isoformat() / "vi"
    folder.mkdir(parents=True)
    (folder / "report.md").write_text("# Báo cáo đã lưu\n", encoding="utf-8")

    code, payload = sa_json(stored, "report", "--date", SESSION.isoformat())

    assert code == 0
    assert payload["items"][0]["source"] == "stored"
    assert sa(stored, "report", "--date", SESSION.isoformat()).stdout.startswith("# Báo cáo đã lưu")
    other = sa_json(stored, "report", "--date", SESSION.isoformat(), "--lang", "en")[1]
    assert other["items"][0]["source"] == "rendered"


def test_an_empty_database_says_there_is_nothing_to_report(
    temp_config: Path, fixed_clock: Callable[[datetime], None]
) -> None:
    fixed_clock(GENERATED_AT)

    result = sa(temp_config, "report")

    assert result.exit_code == 2
    assert "Chưa có dự báo" in result.output


def test_a_run_id_without_a_type_means_a_backtest_report(stored: Path) -> None:
    result = sa(stored, "report", "--run-id", "khong-co")

    assert result.exit_code == 2
    assert "Không có lần backtest" in result.output


def test_a_backtest_report_needs_a_run_id(stored: Path) -> None:
    result = sa(stored, "report", "--type", "backtest")

    assert result.exit_code == 2
    assert "--run-id" in result.output


@pytest.mark.parametrize(("kind", "name"), [("weekly", "2024-W26"), ("review", "2024-06")])
def test_the_periodic_reports_are_written_in_both_languages_and_printed(
    stored: Path, workdir: Path, kind: str, name: str
) -> None:
    code, payload = sa_json(stored, "report", "--type", kind)

    assert code == 0
    [item] = payload["items"]
    assert (item["type"], item["period"], item["lang"]) == (kind, name, "vi")
    folder = workdir / "artifacts" / "reports" / kind / name
    for lang in ("vi", "en"):
        assert VIETNAMESE in (folder / lang / "report.md").read_text(encoding="utf-8")
    english = sa(stored, "report", "--type", kind, "--lang", "en")
    assert english.exit_code == 0, english.output
    written = (folder / "en" / "report.md").read_text(encoding="utf-8")
    assert english.stdout.startswith(written.strip())  # sau đó CLI in thêm dòng `run_id`


def test_the_periodic_reports_exist_only_as_markdown(stored: Path) -> None:
    result = sa(stored, "report", "--type", "weekly", "--format", "html")

    assert result.exit_code == 2
    assert "--format" in result.output


@pytest.mark.parametrize(
    ("option", "value"), [("--type", "yearly"), ("--format", "pdf"), ("--lang", "fr")]
)
def test_a_wrong_choice_is_refused_naming_the_valid_ones(
    stored: Path, option: str, value: str
) -> None:
    result = sa(stored, "report", option, value)

    assert result.exit_code == 2
    assert option in result.output
    assert "Các giá trị hợp lệ" in result.output
