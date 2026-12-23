"""Exporter: hai kênh có sẵn, và một kênh thêm từ `plugins/` mà không sửa lõi (FR-014)."""

from collections.abc import Iterator
from pathlib import Path

import pytest

from stock_analysis import registry
from stock_analysis.adapters.storage.sqlite.repository import SqliteRepository
from stock_analysis.cli.composition import load_builtin_plugins
from stock_analysis.core.models import Language
from stock_analysis.plugin_discovery import discover_plugins
from stock_analysis.reporting.daily_report import DailyReportData, build_daily_report
from stock_analysis.reporting.disclaimer import ENGLISH, VIETNAMESE
from tests.helpers.plugins import copy_plugin, isolated_plugins
from tests.helpers.report_world import (
    GENERATED_AT,
    SESSION,
    config,
    default_forecasts,
    open_repository,
    store,
)

LANGUAGES: tuple[Language, ...] = ("vi", "en")


@pytest.fixture
def report(tmp_path: Path) -> Iterator[DailyReportData]:
    repository: SqliteRepository = open_repository(tmp_path / "db")
    try:
        store(repository, default_forecasts())
        yield build_daily_report(
            repository=repository, config=config(), session=SESSION, generated_at=GENERATED_AT
        )
    finally:
        repository.close()


@pytest.fixture(autouse=True)
def plugins() -> Iterator[None]:
    with isolated_plugins():
        yield


def exporters() -> list[str]:
    return registry.default_registry.ids("exporter")


def test_the_two_built_in_exporters_are_registered() -> None:
    load_builtin_plugins()

    assert exporters() == ["html", "markdown"]
    for entry in registry.default_registry.entries("exporter"):
        assert (entry.version, entry.origin) == ("1", "builtin")


@pytest.mark.parametrize("lang", LANGUAGES)
def test_markdown_writes_report_md_with_the_disclaimer(
    report: DailyReportData, tmp_path: Path, lang: Language
) -> None:
    exporter = registry.create("exporter", "markdown")

    written = exporter.export(report, lang=lang, directory=tmp_path, figures={})

    assert [path.name for path in written] == ["report.md"]
    text = (tmp_path / "report.md").read_text(encoding="utf-8")
    assert str(SESSION) in text
    assert VIETNAMESE in text
    assert ENGLISH in text


@pytest.mark.parametrize("lang", LANGUAGES)
def test_html_writes_a_page_with_its_charts_inline(
    report: DailyReportData, tmp_path: Path, lang: Language
) -> None:
    exporter = registry.create("exporter", "html")
    chart = type("Chart", (), {"svg": b'<?xml version="1.0"?>\n<svg id="MBB"></svg>'})()

    written = exporter.export(report, lang=lang, directory=tmp_path, figures={"MBB": chart})

    assert [path.name for path in written] == ["report.html"]
    text = (tmp_path / "report.html").read_text(encoding="utf-8")
    assert '<svg id="MBB"></svg>' in text
    assert "<?xml" not in text
    assert VIETNAMESE in text
    assert ENGLISH in text
    assert f'<html lang="{lang}">' in text


def test_an_exporter_dropped_into_plugins_is_found_and_called_without_touching_the_core(
    report: DailyReportData, tmp_path: Path
) -> None:
    plugins_dir = tmp_path / "plugins"
    copy_plugin("dummy_exporter", plugins_dir)
    load_builtin_plugins()

    discover_plugins(plugins_dir)

    assert exporters() == ["dummy_exporter", "html", "markdown"]
    [entry] = [e for e in registry.default_registry.entries("exporter") if e.id == "dummy_exporter"]
    assert entry.origin != "builtin"
    target = tmp_path / "out"
    target.mkdir()
    [written] = registry.create("exporter", "dummy_exporter").export(
        report, lang="vi", directory=target, figures={}
    )
    assert written.read_text(encoding="utf-8").startswith(f"{SESSION} vi MBB,MBB,SSI")
