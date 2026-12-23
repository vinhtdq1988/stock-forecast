"""Giải thích lưu cùng dự báo, bù cho dự báo cũ và không đổi khi mẫu câu đổi (FR-012)."""

from collections.abc import Iterator
from dataclasses import replace
from datetime import date
from pathlib import Path
from typing import Any

import pytest

from stock_analysis.core import run_context
from stock_analysis.core.explain import ExplainTemplates
from stock_analysis.core.models import LANGUAGES, Forecast, ForecastExplanation
from stock_analysis.pipeline.analyze import AnalyzeResult, run_analyze
from stock_analysis.pipeline.explain import ensure_explanations
from tests.helpers.analysis_world import app_context, build_template, copy_world
from tests.helpers.pipeline_world import SYMBOLS, World

AS_OF = date(2024, 6, 28)


@pytest.fixture(scope="module")
def template(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return build_template(tmp_path_factory.mktemp("explanations"))


@pytest.fixture
def world(template: Path, tmp_path: Path) -> Iterator[World]:
    found = copy_world(template, tmp_path / "world")
    # `start_run()` đổi ngữ cảnh toàn cục; thoát `scope()` trả ngữ cảnh về như trước test,
    # để `run_id` không rò sang test sau (vd. `test_backtest_usecase.py` dùng lại `run_id` đó).
    with run_context.scope():
        yield found
    found.repository.close()


def analyze(world: World, **changes: Any) -> tuple[AnalyzeResult, ExplainTemplates]:
    run_context.start_run()
    setup = app_context(world).analysis_setup()
    setup = replace(setup, **changes)
    result = run_analyze(
        setup,
        repository=world.repository,
        calendar=world.calendar,
        clock=world.clock,
        manual=world.sources().manual,
        as_of=AS_OF,
    )
    return result, setup.templates


def stored(world: World, forecasts: list[Forecast]) -> dict[tuple[str, str], ForecastExplanation]:
    found = world.repository.load_explanations([f.forecast_id or "" for f in forecasts])
    return {(item.forecast_id, item.lang): item for item in found}


def test_every_new_forecast_has_both_languages_stored_with_the_template_version(
    world: World,
) -> None:
    result, templates = analyze(world)
    forecasts = world.repository.load_forecasts(run_id=result.run_id)

    explanations = stored(world, forecasts)

    assert len(forecasts) == len(SYMBOLS) * 2
    assert len(explanations) == len(forecasts) * len(LANGUAGES)
    for forecast in forecasts:
        for lang in LANGUAGES:
            item = explanations[forecast.forecast_id or "", lang]
            assert item.backfilled is False
            assert item.template_version == templates.version
            assert forecast.symbol in item.text
    vi = explanations[forecasts[0].forecast_id or "", "vi"].text
    en = explanations[forecasts[0].forecast_id or "", "en"].text
    assert "điểm tin cậy" in vi
    assert "confidence score" in en


def test_the_opening_of_each_stored_text_matches_the_forecast_label(world: World) -> None:
    result, _ = analyze(world)
    forecasts = world.repository.load_forecasts(run_id=result.run_id)
    words = {
        "vi": {"UP": "tăng", "DOWN": "giảm", "SIDEWAYS": "đi ngang"},
        "en": {"UP": "uptrend", "DOWN": "downtrend", "SIDEWAYS": "sideways"},
    }

    explanations = stored(world, forecasts)

    for forecast in forecasts:
        for lang in LANGUAGES:
            opening = explanations[forecast.forecast_id or "", lang].text.split(". ")[0]
            assert words[lang][forecast.label] in opening
            for label, word in words[lang].items():
                if label != forecast.label:
                    assert word not in opening


def test_editing_the_templates_later_does_not_change_what_was_stored(world: World) -> None:
    result, templates = analyze(world)
    forecasts = world.repository.load_forecasts(run_id=result.run_id)
    before = stored(world, forecasts)
    edited = ExplainTemplates(
        version="edited000000",
        texts={
            lang: {
                **text,
                "opening": "ĐÃ SỬA {symbol} {sessions} {label} {score_term} {score} {agreement}",
            }
            for lang, text in templates.texts.items()
        },
        reason_directions=templates.reason_directions,
    )

    added = ensure_explanations(world.repository, edited, app_context(world).config.explanation)

    assert added.added == 0
    assert stored(world, forecasts) == before
    assert all("ĐÃ SỬA" not in item.text for item in before.values())


def test_a_failing_explanation_leaves_no_forecast_for_that_symbol(world: World) -> None:
    broken = ExplainTemplates(version="broken000000", texts={"vi": {}, "en": {}})
    run_context.start_run()
    setup = replace(app_context(world).analysis_setup(), templates=broken)

    result = run_analyze(
        setup,
        repository=world.repository,
        calendar=world.calendar,
        clock=world.clock,
        manual=world.sources().manual,
        as_of=AS_OF,
    )

    assert result.status == "failed"
    assert world.repository.load_forecasts() == []
    assert world.repository.load_signals() == []
    assert {item.status for item in result.symbols} == {"failed"}


# --- ensure_explanations ------------------------------------------------------------------------


def add_old_forecasts(world: World, result: AnalyzeResult) -> list[Forecast]:
    """Dự báo “có từ trước” không có giải thích: bản sao của dự báo vừa lưu, mã khác."""
    originals = world.repository.load_forecasts(run_id=result.run_id)
    copies = [
        original.model_copy(update={"forecast_id": f"old-{index}", "run_id": result.run_id})
        for index, original in enumerate(originals)
    ]
    world.repository.save_forecasts(result.run_id, [], copies)
    return copies


def test_backfill_adds_missing_explanations_and_marks_them(world: World) -> None:
    result, templates = analyze(world)
    old = add_old_forecasts(world, result)
    settings = app_context(world).config.explanation

    summary = ensure_explanations(world.repository, templates, settings)

    assert summary.added == len(old) * len(LANGUAGES)
    assert summary.forecasts_filled == len(old)
    explanations = stored(world, old)
    assert len(explanations) == len(old) * len(LANGUAGES)
    for item in explanations.values():
        assert item.backfilled is True
        assert item.template_version == templates.version
    originals = [f for f in world.repository.load_forecasts(run_id=result.run_id) if f not in old]
    assert all(not item.backfilled for item in stored(world, originals).values())


def test_backfill_twice_adds_nothing_the_second_time(world: World) -> None:
    result, templates = analyze(world)
    add_old_forecasts(world, result)
    settings = app_context(world).config.explanation
    ensure_explanations(world.repository, templates, settings)

    again = ensure_explanations(world.repository, templates, settings)

    assert (again.added, again.forecasts_filled) == (0, 0)


def test_backfill_fills_only_the_missing_language(world: World) -> None:
    result, templates = analyze(world)
    [first, *_] = add_old_forecasts(world, result)
    settings = app_context(world).config.explanation
    world.repository.save_explanations(
        [
            ForecastExplanation(
                forecast_id=first.forecast_id or "",
                lang="vi",
                text="bản gốc",
                template_version="old000000000",
            )
        ]
    )

    ensure_explanations(world.repository, templates, settings, symbols=[first.symbol])

    by_lang = {
        item.lang: item for item in world.repository.load_explanations([first.forecast_id or ""])
    }
    assert by_lang["vi"].text == "bản gốc"
    assert by_lang["en"].backfilled is True


def test_backfill_can_be_limited_to_some_symbols(world: World) -> None:
    result, templates = analyze(world)
    old = add_old_forecasts(world, result)
    settings = app_context(world).config.explanation

    summary = ensure_explanations(world.repository, templates, settings, symbols=["MBB"])

    filled = {
        item.forecast_id
        for item in world.repository.load_explanations([f.forecast_id or "" for f in old])
    }
    assert filled == {f.forecast_id for f in old if f.symbol == "MBB"}
    assert summary.forecasts_filled == len(filled)
