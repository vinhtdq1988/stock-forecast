"""View-model của dashboard (FR-015…FR-019): chỉ đọc, từ dữ liệu đã lưu, không biết FastAPI."""

from collections.abc import Iterator
from dataclasses import replace
from datetime import date, datetime
from pathlib import Path
from typing import Any

import pytest

from stock_analysis.adapters.storage.artifacts import FileArtifactStore
from stock_analysis.adapters.storage.sqlite.repository import SqliteRepository
from stock_analysis.core.calendar import TradingCalendar
from stock_analysis.core.errors import ConfigError
from stock_analysis.core.learned import GuardResult, SafeModeEvent
from stock_analysis.core.models import Contribution, KeyLevels, LabelRule, Reason, Signal
from stock_analysis.pipeline.scorecard import run_scorecard
from stock_analysis.reporting.disclaimer import ENGLISH, VIETNAMESE
from stock_analysis.reporting.locales import load_locales
from stock_analysis.web.banner import Banner, OpenAlert
from stock_analysis.web.views import (
    ApprovalView,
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
    promotion_candidates,
    scorecard_payload,
    symbol_view,
    symbols_payload,
)
from tests.helpers.backtest_frames import forecasts as scoring_frame
from tests.helpers.clock import FakeClock
from tests.helpers.learned import event, params, state
from tests.helpers.pipeline_world import ROOT
from tests.helpers.promotion_world import fill_ready
from tests.helpers.report_world import (
    GENERATED_AT,
    PREVIOUS,
    SESSION,
    SPEC,
    config,
    default_forecasts,
    forecast,
    open_repository,
    store,
    symbols,
)
from tests.helpers.scorecard_rows import scored_rows, stable_forecasts, store_scored

LOCALES = load_locales()
CALENDAR = TradingCalendar.from_yaml(ROOT / "config" / "holidays_vn.yaml")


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

    view = overview_view(
        repository=repository, config=config(), calendar=CALENDAR, now=GENERATED_AT
    )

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

    view = overview_view(
        repository=repository, config=config(), calendar=CALENDAR, now=GENERATED_AT
    )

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

    view = overview_view(
        repository=repository, config=config(), calendar=CALENDAR, now=GENERATED_AT
    )

    assert len(view.cells) == 8
    assert [item.symbol for item in view.missing] == ["VNM"]


@pytest.mark.parametrize(
    ("sessions_ago", "horizon", "kept"),
    [(4, "h5", True), (5, "h5", False), (19, "h20", True), (20, "h20", False)],
)
def test_a_missing_cell_inherits_the_last_forecast_until_it_is_due(
    repository: SqliteRepository, sessions_ago: int, horizon: str, kept: bool
) -> None:
    day = CALENDAR.add_sessions(SESSION, -sessions_ago)
    rule = LabelRule(method="atr", horizon_sessions=int(horizon[1:]), thr=0.02)
    old = forecast("VNM", day, horizon, "DOWN").model_copy(update={"label_rule": rule})
    store(repository, [*default_forecasts(skip=["VNM"]), old])

    view = overview_view(
        repository=repository, config=config(), calendar=CALENDAR, now=GENERATED_AT
    )

    assert view.inherited == ({("VNM", horizon): day} if kept else {})
    assert len(view.cells) == (9 if kept else 8)
    assert view.outlook("VNM") == ("bad" if kept else "unknown")
    assert [item.symbol for item in view.missing] == ["VNM"]


def test_a_newer_forecast_is_never_inherited_by_an_older_session(
    repository: SqliteRepository,
) -> None:
    store(repository, default_forecasts())

    view = overview_view(
        repository=repository,
        config=config(),
        calendar=CALENDAR,
        now=GENERATED_AT,
        session=PREVIOUS,
    )

    assert view.inherited == {}


@pytest.mark.parametrize(
    ("h5", "h20", "expected"),
    [
        ("UP", "UP", "good"),
        ("UP", "SIDEWAYS", "good"),
        ("DOWN", "SIDEWAYS", "bad"),
        ("UP", "DOWN", "mixed"),
        ("SIDEWAYS", "SIDEWAYS", "neutral"),
    ],
)
def test_the_outlook_follows_the_trend_of_both_horizons(
    repository: SqliteRepository, h5: Any, h20: Any, expected: str
) -> None:
    store(repository, [forecast("MBB", SESSION, "h5", h5), forecast("MBB", SESSION, "h20", h20)])

    view = overview_view(
        repository=repository, config=config(), calendar=CALENDAR, now=GENERATED_AT
    )

    assert view.outlook("MBB") == expected


def test_each_cell_lists_the_five_periods_before_the_forecast_it_shows(
    repository: SqliteRepository,
) -> None:
    days = [CALENDAR.add_sessions(SESSION, -count) for count in range(30)]
    rows = [forecast("MBB", day, "h5", "UP") for day in days[:8]]
    rows += [forecast("SSI", day, "h5", "UP") for day in days[2:5]]  # kế thừa từ days[2]
    rows += [forecast("VNM", days[25], "h5", "DOWN")]  # đã đáo hạn, ô không có dự báo
    store(repository, rows)

    view = overview_view(
        repository=repository, config=config(), calendar=CALENDAR, now=GENERATED_AT
    )

    listed = {key: [item.as_of_date for item in items] for key, items in view.recent.items()}
    assert listed == {
        ("MBB", "h5"): days[1:6],
        ("SSI", "h5"): days[3:5],
        ("VNM", "h5"): [days[25]],
    }
    assert view.outlook("VNM") == "unknown"


def test_uncertain_forecasts_only_show_a_lean(repository: SqliteRepository) -> None:
    store(
        repository,
        [
            forecast("MBB", SESSION, "h5", "UP", uncertain=True),
            forecast("MBB", SESSION, "h20", "DOWN"),
            forecast("SSI", SESSION, "h5", "DOWN", uncertain=True),
        ],
    )

    view = overview_view(
        repository=repository, config=config(), calendar=CALENDAR, now=GENERATED_AT
    )

    assert view.outlook("MBB") == "bad"
    assert view.outlook("SSI") == "unknown"
    assert view.outlook("SSI", with_uncertain=True) == "bad"


def test_an_empty_database_gives_an_empty_overview(repository: SqliteRepository) -> None:
    view = overview_view(
        repository=repository, config=config(), calendar=CALENDAR, now=GENERATED_AT
    )

    assert (view.session, view.cells, view.missing) == (None, (), ())
    assert view.symbols == tuple(symbols())


def test_an_older_session_can_be_asked_for(repository: SqliteRepository) -> None:
    store(repository, default_forecasts())

    view = overview_view(
        repository=repository,
        config=config(),
        calendar=CALENDAR,
        now=GENERATED_AT,
        session=PREVIOUS,
    )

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


def learning_config(*, enabled: bool = True) -> Any:
    settings = config()
    learning = settings.learning.model_copy(update={"enabled": enabled})
    return settings.model_copy(update={"learning": learning})


def approvals(repository: SqliteRepository, *, enabled: bool = True) -> ApprovalView:
    return approvals_view(
        repository=repository,
        config=learning_config(enabled=enabled),
        calendar=CALENDAR,
        now=GENERATED_AT,
        current_version=SPEC,
    )


def store_states(repository: SqliteRepository) -> None:
    """Một bản đang dùng và một bản chờ duyệt có trọng số khác."""
    waiting = state(
        "waiting",
        model_spec_version=SPEC,
        params={"h5": params(0.5, 0.3, 0.2)},
        guards=(
            GuardResult(horizon="h5", name="noninferiority", status="passed", value=0.6, limit=0.7),
        ),
    )
    repository.save_learned_state(
        state("used", model_spec_version=SPEC), [event("used", "created", 0)]
    )
    repository.save_state_events([event("used", "approved", 1)])
    repository.save_learned_state(waiting, [event("waiting", "created", 2)])


def test_the_approval_view_is_empty_without_a_waiting_state(repository: SqliteRepository) -> None:
    view = approvals(repository)

    assert (view.items, view.pending) == ((), 0)


def test_a_waiting_state_shows_its_cutoff_weight_changes_guards_and_waiting_time(
    repository: SqliteRepository,
) -> None:
    store_states(repository)

    view = approvals(repository)

    [item] = view.items
    assert (item["state_id"], item["cutoff"]) == ("waiting", date(2024, 5, 31))
    assert item["waiting_sessions"] == 20  # 03/06 đến 28/06/2024, không tính ngày tạo
    trend = next(row for row in item["weights"] if row["analyzer_id"] == "trend")
    assert (trend["horizon"], trend["before"], trend["after"]) == ("h5", 0.6, 0.5)
    assert trend["change"] == pytest.approx(-0.1)
    assert [(row["name"], row["status"]) for row in item["guards"]] == [
        ("noninferiority", "passed")
    ]
    assert item["command"].startswith("sa state approve waiting")
    assert approvals(repository, enabled=False).items == ()


CANDIDATE = "specUNGVIEN1"


def candidates(repository: SqliteRepository, version: Any = lambda _overlay: CANDIDATE) -> Any:
    return promotion_candidates(
        repository=repository,
        config=config(),
        calendar=CALENDAR,
        clock=FakeClock(GENERATED_AT),
        champion_spec=SPEC,
        overlay_version=version,
    )


def test_a_challenger_that_meets_the_conditions_is_shown_with_its_command(
    repository: SqliteRepository,
) -> None:
    fill_ready(repository, champion=SPEC, spec=CANDIDATE)

    [found] = candidates(repository)

    assert (found.model_spec_version, found.experiment_id) == (CANDIDATE, "ung-vien")
    assert found.command == f'sa promote --spec {CANDIDATE} --confirm --note "..."'
    assert set(found.sessions) == {"h5", "h20"}


def test_a_challenger_missing_a_condition_is_not_offered(repository: SqliteRepository) -> None:
    fill_ready(repository, champion=SPEC, spec=CANDIDATE)

    def broken(_overlay: Any) -> str:
        raise ConfigError("file phủ không còn hợp lệ")

    assert candidates(repository, lambda _overlay: "specLECH") == ()
    assert candidates(repository, broken) == ()
    repository.raise_alert("degradation", "h5", "kém đi", at=GENERATED_AT)
    assert candidates(repository) == ()


def test_without_a_state_in_use_the_weights_are_compared_with_the_configuration(
    repository: SqliteRepository,
) -> None:
    repository.save_learned_state(
        state("first", model_spec_version=SPEC), [event("first", "created", 0)]
    )

    [item] = approvals(repository).items

    entries = [entry for entry in config().analyzers if entry.enabled]
    total = sum(entry.weight for entry in entries)
    trend = next(entry.weight for entry in entries if entry.id == "trend")
    row = next(row for row in item["weights"] if row["analyzer_id"] == "trend")
    assert row["before"] == pytest.approx(trend / total)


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
        "approvals": approvals_payload(approvals(repository), lang),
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


def test_the_monitor_payload_has_the_open_safe_mode_or_null(repository: SqliteRepository) -> None:
    payload = every_payload(repository, "vi")["monitor"]

    assert payload["safe_mode"] is None
    assert [alert["kind"] for alert in payload["alerts"]] == ["disk_high"]

    entered = SafeModeEvent(
        kind="enter", actor="system", reason="giá sửa", effective_from=SESSION, at=GENERATED_AT
    )
    found = monitor_payload(replace(banner(), safe_mode=entered), "vi")["safe_mode"]
    assert found == {"effective_from": SESSION, "reason": "giá sửa", "entered_at": GENERATED_AT}


def test_the_approvals_payload_has_the_waiting_states(repository: SqliteRepository) -> None:
    assert every_payload(repository, "vi")["approvals"]["items"] == []

    store_states(repository)

    [item] = approvals_payload(approvals(repository), "en")["items"]
    assert item["state_id"] == "waiting"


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
