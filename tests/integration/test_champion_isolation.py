"""Có challenger trong kho thì mọi đầu ra chính vẫn y như khi không có (spec 003, US1).

Mỗi test tính cùng một đầu ra trên hai kho chỉ khác nhau ở các dòng của challenger.
"""

import shutil
from collections.abc import Iterator
from pathlib import Path

import pytest

from stock_analysis.adapters.storage.artifacts import FileArtifactStore
from stock_analysis.adapters.storage.sqlite.repository import SqliteRepository
from stock_analysis.core.explain import ExplainTemplates
from stock_analysis.pipeline.drift import run_drift
from stock_analysis.pipeline.explain import ensure_explanations
from stock_analysis.pipeline.health import collect_health
from stock_analysis.pipeline.learn import _flagged
from stock_analysis.pipeline.report import run_report, run_weekly
from stock_analysis.pipeline.scorecard import run_scorecard
from stock_analysis.reporting.exporters.markdown import MarkdownExporter
from stock_analysis.reporting.locales import explain_templates, load_locales
from tests.helpers.challenger_world import CALENDAR, CHALLENGER_SPEC, SPEC, fill
from tests.helpers.clock import FakeClock
from tests.helpers.report_world import GENERATED_AT, SESSION, config, open_repository
from tests.helpers.web_world import WebWorld

PAGES = (
    "/",
    "/symbols/MBB",
    "/performance",
    "/approvals",
    "/api/health",
    "/api/forecasts",
    "/api/forecasts/latest",
    "/api/scorecard",
    "/api/data-status",
)


def load_templates() -> ExplainTemplates:
    return explain_templates(load_locales(), {})


@pytest.fixture(scope="module")
def template(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Dựng hai kho một lần cho cả file; mỗi test dùng bản sao riêng."""
    root = tmp_path_factory.mktemp("isolation")
    for name in ("alone", "shadow"):
        repository = open_repository(WebWorld(root / name).db_path.parent)
        fill(repository, with_challenger=name == "shadow")
        repository.close()
    return root


@pytest.fixture
def pair(template: Path, tmp_path: Path) -> tuple[WebWorld, WebWorld]:
    """Kho không có challenger, rồi kho có challenger."""
    shutil.copytree(template, tmp_path / "worlds")
    return WebWorld(tmp_path / "worlds" / "alone"), WebWorld(tmp_path / "worlds" / "shadow")


@pytest.fixture
def repositories(pair: tuple[WebWorld, WebWorld]) -> Iterator[tuple[SqliteRepository, ...]]:
    found = tuple(SqliteRepository(world.db_path) for world in pair)
    yield found
    for repository in found:
        repository.close()


def score(repository: SqliteRepository, directory: Path) -> list[tuple[str, object, str]]:
    result = run_scorecard(
        repository=repository,
        artifacts=FileArtifactStore(directory / "artifacts"),
        config=config(),
        clock=FakeClock(GENERATED_AT),
        code_version="abc123",
    )
    return [(s.model_spec_version, s.payload, s.outcomes_digest) for s in result.snapshots]


def test_the_two_stores_differ_only_by_the_challenger(
    repositories: tuple[SqliteRepository, ...],
) -> None:
    alone, shadow = repositories

    assert alone.load_forecasts(role="challenger") == []
    assert len(shadow.load_forecasts(role="challenger")) == len(shadow.load_forecasts())
    assert shadow.load_outcomes(role="challenger")


def without_challengers(text: str) -> str:
    """Báo cáo tuần sau khi bỏ mục champion–challenger."""
    parts = text.split("\n## ")
    kept = [part for part in parts if not part.startswith("Champion ")]
    assert len(kept) == len(parts) - 1
    return "\n## ".join(kept)


def test_the_daily_and_weekly_reports_are_the_same(
    repositories: tuple[SqliteRepository, ...], tmp_path: Path
) -> None:
    locales, clock = load_locales(), FakeClock(GENERATED_AT)
    daily, weekly = [], []
    for number, repository in enumerate(repositories):
        score(repository, tmp_path / str(number))
        directory = tmp_path / str(number) / "reports"
        done = run_report(
            repository=repository,
            config=config(),
            session=SESSION,
            clock=clock,
            locales=locales,
            templates=load_templates(),
            reports_dir=directory,
            exporters=[("markdown", MarkdownExporter())],
        )
        assert done.errors == {}
        daily.append({f.relative_to(directory): f.read_bytes() for f in done.files})
        periodic = run_weekly(
            repository=repository,
            config=config(),
            session=SESSION,
            clock=clock,
            locales=locales,
            reports_dir=directory,
            current_version=SPEC,
        )
        weekly.append([path.read_text(encoding="utf-8") for path in periodic.files.values()])

    assert daily[0]
    assert daily[0] == daily[1]
    # Phần champion–challenger là phần duy nhất được phép khác.
    for alone, shadow in zip(*weekly, strict=True):
        assert CHALLENGER_SPEC not in alone
        assert CHALLENGER_SPEC in shadow
        assert without_challengers(alone) == without_challengers(shadow)


def test_the_scorecard_never_counts_a_challenger(
    repositories: tuple[SqliteRepository, ...], tmp_path: Path
) -> None:
    alone, shadow = (score(item, tmp_path / str(n)) for n, item in enumerate(repositories))

    assert [spec for spec, *_ in shadow] == [SPEC]
    assert alone == shadow


def test_drift_learning_explanations_and_health_ignore_challengers(
    repositories: tuple[SqliteRepository, ...],
) -> None:
    clock = FakeClock(GENERATED_AT)
    found = []
    for repository in repositories:
        drift = run_drift(
            repository=repository,
            config=config(),
            calendar=CALENDAR,
            clock=clock,
            session=SESSION,
            current_version=SPEC,
        )
        health = collect_health(
            repository=repository,
            config=config(),
            calendar=CALENDAR,
            clock=clock,
            current_version=SPEC,
            since=SESSION,
        )
        backfill = ensure_explanations(repository, load_templates(), config().explanation)
        # Kết quả nghi vấn của challenger không được loại mẫu khỏi lần tái học của champion.
        found.append((drift.measures, health, backfill.added, _flagged(repository)))

    assert found[0][0]
    assert found[0] == found[1]
    assert found[1][3] == {}


# Vòng lặp asyncio trên Windows cần một cặp socket nội bộ; TestClient không mở cổng nào.
@pytest.mark.enable_socket
def test_every_page_of_the_dashboard_is_the_same(
    pair: tuple[WebWorld, WebWorld], tmp_path: Path
) -> None:
    for number, world in enumerate(pair):
        repository = SqliteRepository(world.db_path)
        score(repository, tmp_path / str(number))
        repository.close()
    alone, shadow = (world.signed_in() for world in pair)

    for path in PAGES:
        before, after = alone.get(path), shadow.get(path)
        assert before.status_code == after.status_code == 200, path
        assert before.text == after.text, path
        assert CHALLENGER_SPEC not in after.text, path
