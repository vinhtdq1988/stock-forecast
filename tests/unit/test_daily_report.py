"""Báo cáo hằng ngày: dữ liệu dựng từ các port, bốn đầu ra, chữ “điểm tin cậy”, HTML offline."""

import re
from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path

import pytest

from stock_analysis.adapters.storage.sqlite.repository import SqliteRepository
from stock_analysis.core.learned import SafeModeEvent
from stock_analysis.core.models import Language, ScorecardSnapshot
from stock_analysis.reporting.daily_report import (
    DailyReportData,
    Format,
    build_daily_report,
    render_daily,
)
from stock_analysis.reporting.disclaimer import ENGLISH, VIETNAMESE
from stock_analysis.reporting.locales import Locales, load_locales
from stock_analysis.reporting.price_chart import chart_data, render_chart
from tests.helpers.bars import rising
from tests.helpers.learned import event
from tests.helpers.learned import state as learned_state
from tests.helpers.report_world import (
    GENERATED_AT,
    HORIZONS,
    SESSION,
    SPEC,
    config,
    default_forecasts,
    open_repository,
    run_row,
    store,
    symbols,
)
from tests.helpers.scorecard_rows import NOW, RUN

FORMATS: tuple[Format, ...] = ("md", "html")
LANGUAGES: tuple[Language, ...] = ("vi", "en")


@pytest.fixture
def repository(tmp_path: Path) -> Iterator[SqliteRepository]:
    found = open_repository(tmp_path)
    yield found
    found.close()


@pytest.fixture(scope="module")
def locales() -> Locales:
    return load_locales()


def build(repository: SqliteRepository) -> DailyReportData:
    return build_daily_report(
        repository=repository, config=config(), session=SESSION, generated_at=GENERATED_AT
    )


def snapshot(payload: dict[str, object] | None = None) -> ScorecardSnapshot:
    return ScorecardSnapshot(
        data_day=SESSION,
        model_spec_version=SPEC,
        outcomes_digest="d" * 16,
        payload=payload or {"cells": [], "band_reason": "no_backtest"},
        run_id=RUN,
        code_version="abc123",
        created_at=NOW,
    )


# --- tổng quan ---------------------------------------------------------------------------------


def test_the_overview_has_five_symbols_by_two_horizons_in_config_order(
    repository: SqliteRepository,
) -> None:
    store(repository, default_forecasts())

    data = build(repository)

    assert [(row.symbol, row.horizon) for row in data.overview] == [
        (name, horizon) for name in symbols() for horizon in HORIZONS
    ]
    assert len(data.overview) == 10
    assert data.session == SESSION
    assert data.generated_at == GENERATED_AT
    assert data.model_spec_version == SPEC
    assert data.horizons == HORIZONS


def test_the_overview_says_what_changed_since_the_previous_session(
    repository: SqliteRepository,
) -> None:
    store(repository, default_forecasts())

    rows = {(row.symbol, row.horizon): row for row in build(repository).overview}

    assert (rows["MBB", "h5"].change, rows["MBB", "h5"].previous_label) == ("same", "UP")
    assert (rows["MBB", "h20"].change, rows["MBB", "h20"].previous_label) == ("changed", "UP")
    assert rows["MBB", "h20"].label == "DOWN"
    assert (rows["VCB", "h5"].change, rows["VCB", "h5"].previous_label) == ("new", None)


def test_a_row_carries_scores_levels_and_both_explanations(repository: SqliteRepository) -> None:
    store(repository, default_forecasts())

    [row] = [r for r in build(repository).overview if (r.symbol, r.horizon) == ("VNM", "h5")]

    assert row.score == pytest.approx(0.6)
    assert row.uncertain is True
    assert row.calibrated is False
    assert row.explanation["vi"].startswith("Giải thích VNM h5")
    assert row.explanation["en"].startswith("Explanation VNM h5")


def test_only_the_first_live_forecast_of_each_key_is_shown(repository: SqliteRepository) -> None:
    forecasts = default_forecasts()
    store(repository, forecasts)

    again = [
        item.model_copy(
            update={"forecast_id": f"{item.forecast_id}-late", "created_at": NOW.replace(hour=23)}
        )
        for item in forecasts
        if item.as_of_date == SESSION
    ]
    repository.save_forecasts(RUN, [], again)

    ids = {row.forecast_id for row in build(repository).overview}

    assert not any(found.endswith("-late") for found in ids)


# --- từng mã, dữ liệu, mã thiếu ----------------------------------------------------------------


def test_each_symbol_has_a_section_with_its_data_status(repository: SqliteRepository) -> None:
    store(repository, default_forecasts())
    repository.save_run(run_row("quality", "MBB", "ok"))

    sections = {section.symbol: section for section in build(repository).symbols}

    assert list(sections) == symbols()
    assert [row.horizon for row in sections["MBB"].forecasts] == list(HORIZONS)
    assert sections["MBB"].data.quality_checked is True
    assert sections["MBB"].data.adjusted is False
    # Chưa nạp giá nào: không có phiên giá mới nhất, và dữ liệu coi là cũ.
    assert sections["MBB"].data.last_bar is None
    assert sections["MBB"].data.stale is True


def test_a_symbol_without_a_forecast_still_appears_with_its_reason(
    repository: SqliteRepository,
) -> None:
    store(
        repository,
        default_forecasts(skip={"STB", "VCB"}),
        extra_runs={"STB": run_row("analyze", "STB", "failed", "thiếu dữ liệu giá")},
    )

    data = build(repository)

    assert [item.symbol for item in data.missing] == ["STB", "VCB"]
    assert data.missing[0].reason == "thiếu dữ liệu giá"
    assert data.missing[1].reason is None  # không có dòng nhật ký nào
    assert [section.symbol for section in data.symbols] == ["MBB", "SSI", "VNM"]
    assert len(data.overview) == 6


def test_a_missing_symbol_is_listed_in_every_output(
    repository: SqliteRepository, locales: Locales
) -> None:
    store(
        repository,
        default_forecasts(skip={"STB"}),
        extra_runs={"STB": run_row("analyze", "STB", "failed", "thiếu dữ liệu giá")},
    )
    data = build(repository)

    for lang in LANGUAGES:
        for fmt in FORMATS:
            text = render_daily(data, lang=lang, fmt=fmt, locales=locales)
            assert "STB" in text
            assert "thiếu dữ liệu giá" in text


def test_a_blocked_symbol_is_listed_with_the_gate_reason_in_both_languages(
    repository: SqliteRepository, locales: Locales
) -> None:
    reason = "Bị cổng chất lượng chặn: Có 1 lỗi mức ERROR (Q_OHLC_ORDER ngày 2024-06-18)"
    store(
        repository,
        default_forecasts(skip={"VCB"}),
        extra_runs={"VCB": run_row("analyze", "VCB", "blocked", reason)},
    )

    data = build(repository)

    assert [(item.symbol, item.reason) for item in data.missing] == [("VCB", reason)]
    for lang in LANGUAGES:
        for fmt in FORMATS:
            text = render_daily(data, lang=lang, fmt=fmt, locales=locales)
            assert "VCB" in text
            assert "Q_OHLC_ORDER" in text


def test_a_missing_symbol_without_a_record_gets_a_default_reason(
    repository: SqliteRepository, locales: Locales
) -> None:
    store(repository, default_forecasts(skip={"STB"}))

    data = build(repository)

    assert "không có lý do được ghi lại" in render_daily(data, lang="vi", fmt="md", locales=locales)
    assert "no reason was recorded" in render_daily(data, lang="en", fmt="md", locales=locales)


# --- scorecard và cảnh báo ---------------------------------------------------------------------


def test_the_scorecard_is_empty_until_a_snapshot_exists(
    repository: SqliteRepository, locales: Locales
) -> None:
    store(repository, default_forecasts())

    data = build(repository)

    assert data.scorecard == ()
    assert "chưa có dự báo đáo hạn" in render_daily(data, lang="vi", fmt="md", locales=locales)
    assert "no forecast has matured yet" in render_daily(
        data, lang="en", fmt="html", locales=locales
    )


def test_the_latest_snapshot_of_the_model_spec_is_included(
    repository: SqliteRepository, locales: Locales
) -> None:
    store(repository, default_forecasts())
    repository.save_snapshot(snapshot())

    data = build(repository)

    assert [item.model_spec_version for item in data.scorecard] == [SPEC]
    assert "chưa có backtest cho model spec này" in render_daily(
        data, lang="vi", fmt="html", locales=locales
    )


def test_open_alerts_are_listed(repository: SqliteRepository, locales: Locales) -> None:
    store(repository, default_forecasts())
    repository.raise_alert("disk_high", "disk", "Đĩa đã dùng 91%", at=NOW)

    data = build(repository)

    assert [(a.kind, a.subject, a.message) for a in data.alerts] == [
        ("disk_high", "disk", "Đĩa đã dùng 91%")
    ]
    assert "Đĩa đã dùng 91%" in render_daily(data, lang="vi", fmt="md", locales=locales)
    quiet = replace(data, alerts=())
    assert "Không có cảnh báo đang mở." in render_daily(quiet, lang="vi", fmt="md", locales=locales)


# --- bốn đầu ra --------------------------------------------------------------------------------


@pytest.mark.parametrize("fmt", FORMATS)
@pytest.mark.parametrize("lang", LANGUAGES)
def test_all_four_outputs_end_with_both_disclaimers(
    repository: SqliteRepository, locales: Locales, lang: Language, fmt: Format
) -> None:
    store(repository, default_forecasts())

    text = render_daily(build(repository), lang=lang, fmt=fmt, locales=locales)

    assert VIETNAMESE in text
    assert ENGLISH in text
    assert text.index(VIETNAMESE) < text.index(ENGLISH)
    assert text.rstrip().endswith(ENGLISH if fmt == "md" else "</html>")


@pytest.mark.parametrize("fmt", FORMATS)
@pytest.mark.parametrize("lang", LANGUAGES)
def test_every_output_has_the_overview_explanations_and_session(
    repository: SqliteRepository, locales: Locales, lang: Language, fmt: Format
) -> None:
    store(repository, default_forecasts())

    text = render_daily(build(repository), lang=lang, fmt=fmt, locales=locales)

    assert str(SESSION) in text
    for name in symbols():
        assert name in text
    prefix = "Giải thích" if lang == "vi" else "Explanation"
    assert f"{prefix} MBB h5 UP." in text
    other = "Explanation" if lang == "vi" else "Giải thích"
    assert other not in text


# --- chữ: điểm tin cậy, không phải xác suất -----------------------------------------------------


def test_uncalibrated_forecasts_are_called_confidence_scores_never_probabilities(
    repository: SqliteRepository, locales: Locales
) -> None:
    store(repository, default_forecasts())
    data = build(repository)

    for fmt in FORMATS:
        vietnamese = render_daily(data, lang="vi", fmt=fmt, locales=locales).lower()
        english = render_daily(data, lang="en", fmt=fmt, locales=locales).lower()
        assert "điểm tin cậy" in vietnamese
        assert "xác suất" not in vietnamese
        assert "confidence score" in english
        assert "probability" not in english


def test_a_calibrated_forecast_is_called_a_probability(
    repository: SqliteRepository, locales: Locales
) -> None:
    learned = {"calibrated": True, "learned_state_version": "state-a"}
    store(repository, [item.model_copy(update=learned) for item in default_forecasts()])
    data = build(repository)

    for fmt in FORMATS:
        vietnamese = render_daily(data, lang="vi", fmt=fmt, locales=locales).lower()
        assert "xác suất" in vietnamese
        assert "điểm tin cậy" not in vietnamese
        assert "probability" in render_daily(data, lang="en", fmt=fmt, locales=locales).lower()


# --- tự học và safe mode -----------------------------------------------------------------------


def learned_report(repository: SqliteRepository, *, enabled: bool = True) -> DailyReportData:
    store(repository, default_forecasts())
    for number, name in enumerate(("state-used", "state-waiting")):
        repository.save_learned_state(
            learned_state(name, model_spec_version=SPEC), [event(name, "created", number)]
        )
    repository.save_state_events([event("state-used", "approved", 2)])
    repository.save_safe_mode_event(
        SafeModeEvent(
            kind="enter",
            actor="system",
            reason="nguồn sửa giá <MBB>",
            effective_from=SESSION,
            at=GENERATED_AT,
        )
    )
    settings = config()
    learning = settings.learning.model_copy(update={"enabled": enabled})
    return build_daily_report(
        repository=repository,
        config=settings.model_copy(update={"learning": learning}),
        session=SESSION,
        generated_at=GENERATED_AT,
    )


def test_the_report_names_the_state_in_use_the_waiting_one_and_the_safe_mode(
    repository: SqliteRepository, locales: Locales
) -> None:
    data = learned_report(repository)

    assert data.learning is not None
    assert data.learning.active == "state-used"
    assert [item.state_id for item in data.learning.pending] == ["state-waiting"]
    for lang in LANGUAGES:
        for fmt in FORMATS:
            text = render_daily(data, lang=lang, fmt=fmt, locales=locales)
            assert "state-used" in text
            assert "sa state approve state-waiting" in text
            assert "sa monitor resume" in text
            assert ("nguồn sửa giá <MBB>" in text) == (fmt == "md")  # HTML thoát ký tự


def test_the_learning_section_is_absent_when_learning_is_off(
    repository: SqliteRepository, locales: Locales
) -> None:
    data = learned_report(repository, enabled=False)

    assert data.learning is None
    assert "sa state approve" not in render_daily(data, lang="vi", fmt="md", locales=locales)


def test_learning_without_any_state_says_the_initial_weights_are_used(
    repository: SqliteRepository, locales: Locales
) -> None:
    store(repository, default_forecasts())
    settings = config()
    learning = settings.learning.model_copy(update={"enabled": True})

    data = build_daily_report(
        repository=repository,
        config=settings.model_copy(update={"learning": learning}),
        session=SESSION,
        generated_at=GENERATED_AT,
    )

    assert "trọng số khởi tạo" in render_daily(data, lang="vi", fmt="md", locales=locales)
    assert "initial weights" in render_daily(data, lang="en", fmt="html", locales=locales)


# --- HTML --------------------------------------------------------------------------------------


def test_the_html_page_loads_nothing_from_outside_and_has_a_viewport(
    repository: SqliteRepository, locales: Locales
) -> None:
    store(repository, default_forecasts())
    data = build(repository)
    bars = rising(300).reset_index()
    chart = chart_data(bars, (), as_of=bars["date"].iloc[250].date())
    assert chart is not None
    drawn = render_chart(
        chart,
        {k: k for k in ("price", "bollinger", "support", "resistance", "volume")},
        title="MBB",
    )
    page = render_daily(
        data,
        lang="vi",
        fmt="html",
        locales=locales,
        charts={"MBB": drawn.svg.decode()[drawn.svg.decode().index("<svg") :]},
    )

    assert '<meta name="viewport"' in page
    assert page.count("<svg") == 1
    assert "<link" not in page
    assert "<script" not in page
    assert "@import" not in page
    assert not re.search(r"""(?:src|href)\s*=\s*["']\s*(?:https?:)?//""", page)
    assert "url(http" not in page


def test_the_html_escapes_text_from_the_database(
    repository: SqliteRepository, locales: Locales
) -> None:
    store(
        repository,
        default_forecasts(skip={"STB"}),
        extra_runs={"STB": run_row("analyze", "STB", "failed", "<script>alert(1)</script>")},
    )

    page = render_daily(build(repository), lang="vi", fmt="html", locales=locales)

    assert "<script>alert(1)</script>" not in page
    assert "&lt;script&gt;" in page


def test_a_symbol_without_a_chart_says_so(repository: SqliteRepository, locales: Locales) -> None:
    store(repository, default_forecasts())

    page = render_daily(build(repository), lang="en", fmt="html", locales=locales, charts={})

    assert page.count("No chart (not enough price data).") == 5


# --- template không đọc cơ sở dữ liệu ----------------------------------------------------------


def test_rendering_needs_only_the_data_not_the_database(tmp_path: Path, locales: Locales) -> None:
    repository = open_repository(tmp_path / "closed")
    store(repository, default_forecasts())
    data = build(repository)
    repository.close()

    text = render_daily(data, lang="vi", fmt="md", locales=locales)

    assert "MBB" in text


def test_the_same_data_gives_the_same_text(repository: SqliteRepository, locales: Locales) -> None:
    store(repository, default_forecasts())
    data = build(repository)

    first = render_daily(data, lang="vi", fmt="html", locales=locales)
    second = render_daily(build(repository), lang="vi", fmt="html", locales=locales)

    assert first == second
