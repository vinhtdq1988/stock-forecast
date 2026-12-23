"""View-model của dashboard (FR-015…FR-019): chỉ đọc, từ dữ liệu đã lưu, không biết FastAPI."""

from collections.abc import Iterator
from datetime import date, datetime
from pathlib import Path
from typing import Any

import pytest

from stock_analysis.adapters.storage.artifacts import FileArtifactStore
from stock_analysis.adapters.storage.sqlite.repository import SqliteRepository
from stock_analysis.core.models import Contribution, KeyLevels, Reason, Signal
from stock_analysis.pipeline.scorecard import run_scorecard
from stock_analysis.reporting.disclaimer import ENGLISH, VIETNAMESE
from stock_analysis.reporting.locales import load_locales
from stock_analysis.web.banner import Banner, OpenAlert
from stock_analysis.web.views import (
    NotFoundError,
    approvals_payload,
    approvals_view,
    backtest_payload,
    backtests_payload,
    data_status_payload,
    experiments_payload,
    figure_path,
    forecast_payload,
    forecasts_payload,
    health_payload,
    monitor_payload,
    overview_view,
    performance_view,
    scorecard_payload,
    symbol_view,
    symbols_payload,
)
from tests.helpers.backtest_frames import forecasts as scoring_frame
from tests.helpers.clock import FakeClock
from tests.helpers.report_world import (
    GENERATED_AT,
    PREVIOUS,
    SESSION,
    config,
    default_forecasts,
    forecast,
    open_repository,
    store,
    symbols,
)
from tests.helpers.scorecard_rows import scored_rows, stable_forecasts, store_scored

LOCALES = load_locales()


@pytest.fixture
def repository(tmp_path: Path) -> Iterator[SqliteRepository]:
    found = open_repository(tmp_path / "db")
    yield found
    found.close()


def signal(name: str, direction: int, text: str, strength: float) -> Signal:
    return Signal(
        symbol="MBB",
        as_of_date=SESSION,
        analyzer_id=name,
        analyzer_version="1",
        horizon="h5",
        direction=direction,  # type: ignore[arg-type]  # Direction là Literal[-1, 0, 1]
        strength=strength,
        confidence=0.8,
        rationale=(Reason(code=f"{name}_reason", text=text),),
        signal_id=f"sig-{name}",
    )


def detailed_forecasts() -> list[Any]:
    """Mặc định, nhưng MBB h5 có vùng giá, hai tín hiệu ngược chiều nhau và đóng góp."""
    detailed = forecast("MBB", SESSION, "h5", "UP").model_copy(
        update={
            "key_levels": KeyLevels(supports=(24_000.0,), resistances=(26_000.0,)),
            "signals_ref": ("sig-trend", "sig-momentum", "sig-volume"),
            "contributions": (
                Contribution(
                    analyzer_id="momentum", weight=0.3, direction=-1, effective_contribution=0.1
                ),
                Contribution(
                    analyzer_id="trend", weight=0.5, direction=1, effective_contribution=0.6
                ),
            ),
        }
    )
    return [
        detailed if (item.symbol, item.horizon, item.as_of_date) == ("MBB", "h5", SESSION) else item
        for item in default_forecasts()
    ]


SIGNALS = [
    signal("trend", 1, "Giá nằm trên đường trung bình", 0.9),
    signal("momentum", -1, "Động lượng đang yếu đi <b>nhanh</b>", 0.6),
    signal("volume", -1, "Khối lượng giảm", 0.2),
]


# --- tổng quan --------------------------------------------------------------------------------


def test_the_overview_has_ten_cells_with_trend_score_agreement_and_change(
    repository: SqliteRepository,
) -> None:
    store(repository, default_forecasts())

    view = overview_view(repository=repository, config=config(), now=GENERATED_AT)

    assert view.session == SESSION
    assert view.symbols == tuple(symbols())
    assert len(view.cells) == 10
    assert {(cell.symbol, cell.horizon) for cell in view.cells} == {
        (symbol, horizon) for symbol in symbols() for horizon in ("h5", "h20")
    }
    first = view.cells[0]
    assert (first.label, first.score, first.agreement) == ("UP", 0.6, 0.8)
    assert view.calibrated is False
    assert view.missing == ()


def test_the_change_from_the_previous_session_is_changed_same_or_new(
    repository: SqliteRepository,
) -> None:
    store(repository, default_forecasts())

    view = overview_view(repository=repository, config=config(), now=GENERATED_AT)

    change = {(cell.symbol, cell.horizon): cell.change for cell in view.cells}
    assert change["MBB", "h5"] == "same"
    assert change["MBB", "h20"] == "changed"
    assert change["SSI", "h5"] == "new"  # chưa có phiên trước để so
    previous = next(cell for cell in view.cells if (cell.symbol, cell.horizon) == ("MBB", "h20"))
    assert previous.previous_label == "UP"


def test_a_symbol_without_a_forecast_stays_in_the_overview_with_its_reason(
    repository: SqliteRepository,
) -> None:
    store(repository, default_forecasts(skip=["VNM"]))

    view = overview_view(repository=repository, config=config(), now=GENERATED_AT)

    assert len(view.cells) == 8
    assert [item.symbol for item in view.missing] == ["VNM"]


def test_an_empty_database_gives_an_empty_overview(repository: SqliteRepository) -> None:
    view = overview_view(repository=repository, config=config(), now=GENERATED_AT)

    assert (view.session, view.cells, view.missing) == (None, (), ())
    assert view.symbols == tuple(symbols())


def test_an_older_session_can_be_asked_for(repository: SqliteRepository) -> None:
    store(repository, default_forecasts())

    view = overview_view(repository=repository, config=config(), now=GENERATED_AT, session=PREVIOUS)

    assert view.session == PREVIOUS
    assert {cell.symbol for cell in view.cells} == {"MBB"}


# --- chi tiết một mã --------------------------------------------------------------------------


def detailed(repository: SqliteRepository, reports_dir: Path | None = None, **changes: Any) -> Any:
    store(repository, detailed_forecasts(), signals=SIGNALS)
    return symbol_view(
        repository=repository,
        config=config(),
        now=GENERATED_AT,
        symbol="MBB",
        lang="vi",
        reports_dir=reports_dir,
        **changes,
    )


def test_the_symbol_view_has_the_explanation_the_price_zone_and_the_methods(
    repository: SqliteRepository,
) -> None:
    view = detailed(repository)

    assert (view.symbol, view.session) == ("MBB", SESSION)
    h5 = next(item for item in view.forecasts if item.row.horizon == "h5")
    assert h5.row.explanation["vi"].startswith("Giải thích MBB h5")
    assert h5.row.explanation["en"].startswith("Explanation MBB h5")
    assert (h5.row.supports, h5.row.resistances) == ((24_000.0,), (26_000.0,))
    assert [(item.analyzer_id, item.contribution) for item in h5.methods] == [
        ("trend", 0.6),
        ("momentum", 0.1),
    ]


def test_opposing_reasons_come_from_signals_against_the_label_strongest_first(
    repository: SqliteRepository,
) -> None:
    view = detailed(repository)

    h5 = next(item for item in view.forecasts if item.row.horizon == "h5")
    assert h5.opposing == ("Động lượng đang yếu đi <b>nhanh</b>", "Khối lượng giảm")
    h20 = next(item for item in view.forecasts if item.row.horizon == "h20")
    assert h20.opposing == ()


def test_the_number_of_opposing_reasons_follows_the_config(repository: SqliteRepository) -> None:
    store(repository, detailed_forecasts(), signals=SIGNALS)
    one = config().model_copy(
        update={"explanation": config().explanation.model_copy(update={"max_opposing": 1})}
    )

    view = symbol_view(repository=repository, config=one, now=GENERATED_AT, symbol="MBB", lang="vi")

    h5 = next(item for item in view.forecasts if item.row.horizon == "h5")
    assert h5.opposing == ("Động lượng đang yếu đi <b>nhanh</b>",)


def test_a_missing_figure_does_not_stop_the_view(
    repository: SqliteRepository, tmp_path: Path
) -> None:
    view = detailed(repository, reports_dir=tmp_path / "reports")

    assert view.figure_url is None
    assert len(view.forecasts) == 2


def test_an_existing_figure_gives_its_url(repository: SqliteRepository, tmp_path: Path) -> None:
    reports = tmp_path / "reports"
    target = figure_path(reports, SESSION, "vi", "MBB")
    target.parent.mkdir(parents=True)
    target.write_text("<svg/>", encoding="utf-8")

    view = detailed(repository, reports_dir=reports)

    assert view.figure_url == f"/figures/{SESSION}/MBB.svg"


def test_the_figure_of_the_other_language_is_not_taken_for_this_one(
    repository: SqliteRepository, tmp_path: Path
) -> None:
    reports = tmp_path / "reports"
    other = figure_path(reports, SESSION, "en", "MBB")
    other.parent.mkdir(parents=True)
    other.write_text("<svg/>", encoding="utf-8")

    assert detailed(repository, reports_dir=reports).figure_url is None


def test_a_symbol_without_a_forecast_still_has_a_view_with_the_data_status(
    repository: SqliteRepository,
) -> None:
    store(repository, default_forecasts(skip=["VNM"]))

    view = symbol_view(
        repository=repository, config=config(), now=GENERATED_AT, symbol="VNM", lang="vi"
    )

    assert view.forecasts == ()
    assert view.data.stale  # chưa có giá nào


def test_a_symbol_outside_the_config_is_not_found(repository: SqliteRepository) -> None:
    store(repository, default_forecasts())

    with pytest.raises(NotFoundError):
        symbol_view(
            repository=repository, config=config(), now=GENERATED_AT, symbol="AAPL", lang="vi"
        )


# --- hiệu quả thực tế -------------------------------------------------------------------------


SPEC_A, SPEC_B = "specAAAAAAAA", "specBBBBBBBB"


def scored(repository: SqliteRepository, tmp_path: Path) -> None:
    store_scored(
        repository,
        {
            SPEC_A: scored_rows(scoring_frame(), spec=SPEC_A),
            SPEC_B: scored_rows(stable_forecasts(10, seed=1), spec=SPEC_B),
        },
    )
    run_scorecard(
        repository=repository,
        artifacts=FileArtifactStore(tmp_path / "artifacts"),
        config=config(),
        clock=FakeClock(GENERATED_AT),
        code_version="abc123",
    )


def test_performance_with_nothing_matured_says_so_in_both_languages(
    repository: SqliteRepository,
) -> None:
    vi = performance_view(repository=repository, locales=LOCALES, lang="vi")
    en = performance_view(repository=repository, locales=LOCALES, lang="en")

    assert vi.empty == "chưa có dự báo đáo hạn"
    assert en.empty == "no forecast has matured yet"
    assert vi.specs == ()


def test_performance_comes_from_the_latest_snapshot_of_each_model_spec(
    repository: SqliteRepository, tmp_path: Path
) -> None:
    scored(repository, tmp_path)

    view = performance_view(repository=repository, locales=LOCALES, lang="vi")

    assert view.empty is None
    assert [spec.model_spec_version for spec in view.specs] == [SPEC_A, SPEC_B]


def test_a_cell_without_enough_samples_is_flagged_and_has_no_good_or_bad_label(
    repository: SqliteRepository, tmp_path: Path
) -> None:
    scored(repository, tmp_path)

    view = performance_view(repository=repository, locales=LOCALES, lang="vi")

    small = next(spec for spec in view.specs if spec.model_spec_version == SPEC_B)
    insufficient = [row for row in small.rows if row.status == "insufficient"]
    assert insufficient
    for row in insufficient:
        assert row.status_text.startswith("chưa đủ")  # chưa đủ mẫu / chưa đủ phiên có kết quả
        assert all(metric.quality == "none" for metric in row.metrics)
        assert all(
            metric.value != "—" for metric in row.metrics if row.reason == "low_effective_samples"
        )


# --- chờ duyệt và API -------------------------------------------------------------------------


def test_the_approval_view_is_empty_until_the_learning_phase() -> None:
    view = approvals_view()

    assert (view.items, view.pending) == ((), 0)


def banner() -> Banner:
    return Banner(
        latest_data=SESSION,
        expected_session=SESSION,
        sessions_behind=0,
        stale=False,
        missed=(),
        alerts=(OpenAlert("disk_high", "disk", "Đĩa đầy 91%"),),
        pending_approvals=0,
    )


def every_payload(repository: SqliteRepository, lang: Any) -> dict[str, dict[str, Any]]:
    store(repository, default_forecasts())
    one = default_forecasts()[0].forecast_id or ""
    settings = config()
    return {
        "health": health_payload(banner(), lang),
        "symbols": symbols_payload(repository=repository, config=settings, lang=lang, session=None),
        "forecasts": forecasts_payload(repository=repository, config=settings, lang=lang),
        "forecast": forecast_payload(repository=repository, forecast_id=one, lang=lang),
        "scorecard": scorecard_payload(repository=repository, lang=lang),
        "monitor": monitor_payload(banner(), lang),
        "approvals": approvals_payload(lang),
        "experiments": experiments_payload(repository=repository, lang=lang),
        "backtests": backtests_payload(repository=repository, lang=lang),
        "data-status": data_status_payload(
            repository=repository, config=settings, lang=lang, now=GENERATED_AT, session=None
        ),
    }


@pytest.mark.parametrize("lang", ["vi", "en"])
def test_every_api_payload_has_the_disclaimer_and_the_language(
    repository: SqliteRepository, lang: str
) -> None:
    for name, payload in every_payload(repository, lang).items():
        assert payload["lang"] == lang, name
        assert payload["disclaimer"] == {"vi": VIETNAMESE, "en": ENGLISH}, name


def test_the_monitor_payload_has_no_safe_mode_yet(repository: SqliteRepository) -> None:
    payload = every_payload(repository, "vi")["monitor"]

    assert payload["safe_mode"] is None
    assert [alert["kind"] for alert in payload["alerts"]] == ["disk_high"]


def test_the_approvals_payload_is_empty(repository: SqliteRepository) -> None:
    assert every_payload(repository, "vi")["approvals"]["items"] == []


def test_forecasts_are_paged_by_the_configured_page_size(repository: SqliteRepository) -> None:
    store(repository, default_forecasts())
    small = config().model_copy(
        update={
            "delivery": config().delivery.model_copy(
                update={
                    "dashboard": config().delivery.dashboard.model_copy(update={"page_size": 5})
                }
            )
        }
    )

    first = forecasts_payload(repository=repository, config=small, lang="vi", page=1)
    last = forecasts_payload(repository=repository, config=small, lang="vi", page=3)

    assert (first["page_size"], first["total"], len(first["items"])) == (5, 12, 5)
    assert len(last["items"]) == 2
    assert first["items"][0]["as_of_date"] == SESSION


def test_the_forecasts_payload_can_be_limited_to_one_symbol_and_refuses_unknown_ones(
    repository: SqliteRepository,
) -> None:
    store(repository, default_forecasts())

    mbb = forecasts_payload(repository=repository, config=config(), lang="vi", symbol="MBB")

    assert {item["symbol"] for item in mbb["items"]} == {"MBB"}
    with pytest.raises(NotFoundError):
        forecasts_payload(repository=repository, config=config(), lang="vi", symbol="AAPL")


def test_one_forecast_has_its_explanation_in_both_languages(repository: SqliteRepository) -> None:
    payload = every_payload(repository, "en")["forecast"]

    assert set(payload["explanation"]) == {"vi", "en"}


def test_an_unknown_forecast_or_backtest_is_not_found(repository: SqliteRepository) -> None:
    store(repository, default_forecasts())

    with pytest.raises(NotFoundError):
        forecast_payload(repository=repository, forecast_id="khong-co", lang="vi")
    with pytest.raises(NotFoundError):
        backtest_payload(repository=repository, run_id="khong-co", lang="vi")


def test_the_data_status_lists_every_configured_symbol(repository: SqliteRepository) -> None:
    payload = every_payload(repository, "vi")["data-status"]

    assert [item["symbol"] for item in payload["items"]] == sorted(symbols())
    assert payload["session"] == SESSION


def test_the_session_of_a_payload_is_a_date(repository: SqliteRepository) -> None:
    payload = every_payload(repository, "vi")["symbols"]

    assert isinstance(payload["session"], date)
    assert not isinstance(payload["session"], datetime)
