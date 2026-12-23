"""Bảng điểm thành chữ và dữ liệu cho HTML: chưa đủ mẫu, chưa có dự báo đáo hạn, không nhãn sớm."""

from datetime import UTC, date, datetime
from typing import Any

import pytest

from stock_analysis.backtest.scorecard import ScorecardSettings, build_scorecard
from stock_analysis.core.models import Language, ScorecardSnapshot
from stock_analysis.reporting.locales import Locales, load_locales
from stock_analysis.reporting.scorecard_report import scorecard_markdown, scorecard_view
from tests.helpers.backtest_frames import BOOTSTRAP, forecasts
from tests.helpers.scorecard_rows import scored_rows, stable_forecasts

DAY = date(2024, 7, 12)
NOW = datetime(2024, 7, 12, 22, 0, tzinfo=UTC)


@pytest.fixture(scope="module")
def locales() -> Locales:
    return load_locales()


def settings(**changes: Any) -> ScorecardSettings:
    values: dict[str, Any] = {
        "horizons": {"h5": 5},
        "windows": (60, 120),
        "band": (0.05, 0.95),
        "min_effective_samples": 1,
        "bootstrap": BOOTSTRAP,
        "seed": 3,
    }
    return ScorecardSettings(**{**values, **changes})


def snapshot(payload: dict[str, Any], spec: str = "spec00000001") -> ScorecardSnapshot:
    return ScorecardSnapshot(
        data_day=DAY,
        model_spec_version=spec,
        backtest_run_id=None,
        outcomes_digest="d" * 16,
        payload=payload,
        run_id="00000000-0000-4000-8000-000000000002",
        code_version="abc123",
        created_at=NOW,
    )


def payload_of(**changes: Any) -> dict[str, Any]:
    backtest = changes.pop("backtest", None)
    return build_scorecard(
        scored_rows(forecasts(), analyzers=("trend",)),
        backtest=backtest,
        settings=settings(**changes),
    )


def test_no_snapshot_says_no_forecast_has_matured_yet(locales: Locales) -> None:
    sentences: dict[Language, str] = {
        "vi": "chưa có dự báo đáo hạn",
        "en": "no forecast has matured yet",
    }
    for lang, sentence in sentences.items():
        view = scorecard_view([], locales, lang)

        assert view.empty == sentence
        assert view.specs == ()
        assert sentence in scorecard_markdown(view, locales)


def test_the_table_has_a_row_per_horizon_and_window(locales: Locales) -> None:
    view = scorecard_view([snapshot(payload_of())], locales, "vi")

    assert view.empty is None
    [spec] = view.specs
    assert [(row.horizon, row.window) for row in spec.rows] == [
        ("h5", "60"),
        ("h5", "120"),
        ("h5", "all"),
    ]
    assert [row.window_label for row in spec.rows] == ["60 phiên", "120 phiên", "lũy kế"]
    last = spec.rows[-1]
    assert (last.n, last.status, last.status_text) == (148, "ok", "đủ mẫu")
    assert [metric.key for metric in last.metrics] == [
        "balanced_accuracy",
        "brier",
        "directional_diff",
    ]
    assert all(metric.value != "—" for metric in last.metrics)


def test_a_window_without_enough_sessions_has_no_numbers(locales: Locales) -> None:
    view = scorecard_view([snapshot(payload_of())], locales, "vi")

    row = view.specs[0].rows[1]  # 120 phiên, nhưng chỉ có 74 phiên có kết quả
    assert row.status_text == "chưa đủ phiên có kết quả"
    assert row.metrics == ()
    markdown = scorecard_markdown(view, locales)
    assert "chưa đủ phiên có kết quả" in markdown


def test_too_few_effective_samples_keep_numbers_but_get_no_good_or_bad_label(
    locales: Locales,
) -> None:
    backtest = stable_forecasts(400, seed=2, hit=0.0)
    payload = payload_of(min_effective_samples=10**6, backtest=backtest)
    # Dự báo thật tốt hơn hẳn backtest: nếu đủ mẫu thì ô này đã là “tốt”.
    view = scorecard_view([snapshot(payload)], locales, "vi", window="all")

    [row] = view.specs[0].rows
    assert row.status_text == "chưa đủ mẫu"
    for metric in row.metrics:
        assert metric.value != "—"
        assert metric.interval != ""
        assert metric.quality == "none"
        assert metric.note == ""
    line = next(
        text for text in scorecard_markdown(view, locales).splitlines() if "chưa đủ mẫu" in text
    )
    assert "tốt" not in line
    assert "xấu" not in line
    assert "dải" not in line


def test_a_sufficient_cell_is_marked_good_or_bad_by_the_metric_polarity(locales: Locales) -> None:
    # Dự báo thật đúng khoảng 80%: so với backtest luôn đúng thì kém, so với đoán mò thì tốt.
    worse = stable_forecasts(400, seed=2, hit=1.0)
    better = stable_forecasts(400, seed=2, hit=0.0)

    below = scorecard_view([snapshot(payload_of(backtest=worse))], locales, "vi", window="all")
    above = scorecard_view([snapshot(payload_of(backtest=better))], locales, "vi", window="all")

    bad = {m.key: m for m in below.specs[0].rows[0].metrics}
    good = {m.key: m for m in above.specs[0].rows[0].metrics}
    assert (bad["balanced_accuracy"].position, bad["balanced_accuracy"].quality) == ("below", "bad")
    assert (bad["brier"].position, bad["brier"].quality) == ("above", "bad")
    assert (good["balanced_accuracy"].position, good["balanced_accuracy"].quality) == (
        "above",
        "good",
    )
    assert (good["brier"].position, good["brier"].quality) == ("below", "good")
    assert "xấu" in bad["brier"].note
    assert "tốt" in good["brier"].note


def test_without_a_backtest_the_view_says_there_is_no_band(locales: Locales) -> None:
    view = scorecard_view([snapshot(payload_of())], locales, "vi")

    assert view.specs[0].band_note == "chưa có backtest cho model spec này"
    assert "chưa có backtest cho model spec này" in scorecard_markdown(view, locales)
    assert all(metric.band == "" for metric in view.specs[0].rows[-1].metrics)


def test_baseline_differences_are_listed_for_the_cumulative_window(locales: Locales) -> None:
    view = scorecard_view([snapshot(payload_of())], locales, "vi")

    [accuracy, brier, directional] = view.specs[0].baselines
    assert (accuracy.horizon, accuracy.metric) == ("h5", "Độ chính xác cân bằng")
    assert len(accuracy.items) == 5
    assert accuracy.items[0][1].startswith(("+", "-"))
    markdown = scorecard_markdown(view, locales)
    assert "đoán ngẫu nhiên" in markdown
    assert brier.metric.startswith("Brier")
    assert directional.horizon == "h5"


def test_symbols_and_methods_are_shown_without_a_band(locales: Locales) -> None:
    snapshots = [snapshot(payload_of())]

    symbols = scorecard_view(snapshots, locales, "vi", kind="symbol", window="all")
    methods = scorecard_view(snapshots, locales, "vi", kind="analyzer", window="all")

    assert [row.scope for row in symbols.specs[0].rows] == ["AAA", "BBB"]
    assert [row.scope for row in methods.specs[0].rows] == ["trend"]
    for view in (symbols, methods):
        for metric in view.specs[0].rows[0].metrics:
            assert metric.band == ""
            assert metric.value != "—"


def test_each_model_spec_has_its_own_section(locales: Locales) -> None:
    first = snapshot(payload_of(), "specAAAAAAAA")
    second = snapshot(payload_of(), "specBBBBBBBB")

    markdown = scorecard_markdown(scorecard_view([first, second], locales, "vi"), locales)

    assert markdown.count("## Model spec") == 2
    assert "specAAAAAAAA" in markdown
    assert "specBBBBBBBB" in markdown


def test_the_filters_keep_only_the_chosen_horizon_and_window(locales: Locales) -> None:
    view = scorecard_view(
        [snapshot(payload_of())], locales, "vi", kind="all", window="60", horizon="h5"
    )
    assert [(row.horizon, row.window) for row in view.specs[0].rows] == [("h5", "60")]

    none = scorecard_view([snapshot(payload_of())], locales, "vi", horizon="h20")
    assert none.specs[0].rows == ()


@pytest.mark.parametrize("lang", ["vi", "en"])
def test_both_languages_render_every_part(locales: Locales, lang: Language) -> None:
    payload = payload_of(backtest=stable_forecasts(400, seed=2))

    markdown = scorecard_markdown(scorecard_view([snapshot(payload)], locales, lang), locales)

    assert markdown.startswith("# ")
    assert "|" in markdown
    assert "None" not in markdown
    assert "nan" not in markdown.lower()


def test_english_uses_english_words(locales: Locales) -> None:
    markdown = scorecard_markdown(scorecard_view([snapshot(payload_of())], locales, "en"), locales)

    assert "Balanced accuracy" in markdown
    assert "cumulative" in markdown
    assert "no backtest for this model spec yet" in markdown
