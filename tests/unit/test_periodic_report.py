"""Báo cáo tuần và gói xem xét tháng (FR-038): nội dung, hai ngôn ngữ, và điều kiện đề xuất loại."""

import uuid
from collections.abc import Iterator
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import pytest

from stock_analysis.adapters.storage.artifacts import FileArtifactStore
from stock_analysis.adapters.storage.sqlite.repository import SqliteRepository
from stock_analysis.config.schema import AppConfig
from stock_analysis.core.calendar import TradingCalendar
from stock_analysis.core.learned import LearnedState, MonitorEvent, SafeModeEvent
from stock_analysis.core.models import (
    EXPLORATION,
    LANGUAGES,
    BacktestRun,
    ConfigVersion,
    Experiment,
    Language,
)
from stock_analysis.pipeline.report import run_review, run_weekly, weekly_data
from stock_analysis.pipeline.scorecard import run_scorecard
from stock_analysis.reporting.disclaimer import ENGLISH, VIETNAMESE
from stock_analysis.reporting.locales import load_locales
from stock_analysis.reporting.periodic_report import (
    calibration_rows,
    removal_findings,
)
from stock_analysis.web.periodic import periodic_view
from tests.helpers.backtest_frames import forecasts as scoring_frame
from tests.helpers.challenger_world import sessions
from tests.helpers.clock import FakeClock
from tests.helpers.learned import event, params, state
from tests.helpers.pipeline_world import ROOT
from tests.helpers.promotion_world import fill_ready
from tests.helpers.report_world import GENERATED_AT, SESSION, config, open_repository
from tests.helpers.scorecard_rows import scored_rows, stable_forecasts, store_scored

SPEC = "specREPORT001"
LOCALES = load_locales()
CALENDAR = TradingCalendar.from_yaml(ROOT / "config" / "holidays_vn.yaml")
FLOOR = 0.02


def learning_config() -> AppConfig:
    found = config()
    return found.model_copy(
        update={"learning": found.learning.model_copy(update={"enabled": True})}
    )


def spec_state(name: str, cutoff: date, *weights: float, **changes: Any) -> LearnedState:
    chosen = params(*weights)
    return state(
        name,
        model_spec_version=SPEC,
        cutoff=cutoff,
        params={"h5": chosen, "h20": chosen},
        **changes,
    )


@pytest.fixture
def repository(tmp_path: Path) -> Iterator[SqliteRepository]:
    found = open_repository(tmp_path / "db")
    yield found
    found.close()


def weekly(repository: SqliteRepository, directory: Path, lang: Language = "vi") -> str:
    result = run_weekly(
        repository=repository,
        config=learning_config(),
        session=SESSION,
        clock=FakeClock(GENERATED_AT),
        locales=LOCALES,
        reports_dir=directory,
        current_version=SPEC,
    )
    return result.files[lang].read_text(encoding="utf-8")


def review(repository: SqliteRepository, directory: Path, lang: Language = "vi") -> str:
    result = run_review(
        repository=repository,
        config=learning_config(),
        session=SESSION,
        clock=FakeClock(GENERATED_AT),
        calendar=CALENDAR,
        locales=LOCALES,
        reports_dir=directory,
        current_version=SPEC,
    )
    return result.files[lang].read_text(encoding="utf-8")


# --- báo cáo tuần ------------------------------------------------------------------------------


def fill_week(repository: SqliteRepository, tmp_path: Path) -> None:
    rows = scored_rows(scoring_frame(), analyzers=("trend", "momentum"), spec=SPEC)
    store_scored(repository, {SPEC: rows})
    run_scorecard(
        repository=repository,
        artifacts=FileArtifactStore(tmp_path / "artifacts"),
        config=config(),
        clock=FakeClock(GENERATED_AT),
        code_version="abc123",
    )
    first = spec_state("state-old", date(2024, 5, 3), 0.5, 0.3, 0.2)
    second = spec_state("state-new", date(2024, 5, 31), 0.6, 0.25, 0.15)
    repository.save_learned_state(first, [event("state-old", "created", 0)])
    repository.save_learned_state(second, [event("state-new", "created", 1)])
    repository.raise_alert("drift", "feature:ret_1", "Số đo vượt ngưỡng", at=GENERATED_AT)
    old = datetime(2024, 5, 2, 8, 0, tzinfo=UTC)
    alert = repository.raise_alert("disk_high", "disk", "Đĩa đầy tháng trước", at=old)
    repository.acknowledge(alert.alert_id or 0, at=old)
    for day in (SESSION, date(2024, 6, 3)):
        repository.save_monitor_events(
            [
                MonitorEvent(
                    kind="data_revised",
                    key=f"data_revised:MBB:{day}",
                    session=day,
                    payload={"symbol": "MBB", "date": day.isoformat(), "old": 10.0, "new": 11.0},
                    at=GENERATED_AT,
                )
            ]
        )


def test_the_weekly_report_covers_methods_calibration_weights_alerts_and_data_events(
    repository: SqliteRepository, tmp_path: Path
) -> None:
    fill_week(repository, tmp_path)

    text = weekly(repository, tmp_path / "reports")

    assert "2024-06-24" in text  # tuần bắt đầu từ thứ Hai
    assert str(SESSION) in text
    assert "ECE" in text
    assert "n hiệu dụng" in text
    assert "trend 0.500" in text
    assert "trend 0.600" in text
    assert text.index("2024-05-03") < text.index("2024-05-31")
    assert "Số đo vượt ngưỡng" in text
    assert "Đĩa đầy tháng trước" not in text
    assert "| MBB | 2024-06-28 |" in text
    assert "| MBB | 2024-06-03 |" not in text


def test_the_weekly_report_lists_every_method_of_the_scorecard(
    repository: SqliteRepository, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fill_week(repository, tmp_path)
    [snapshot] = repository.list_snapshots()
    cell = {
        "kind": "analyzer",
        "scope": "quant",
        "horizon": "h5",
        "window": "all",
        "n": 77,
        "status": "insufficient",
        "reason": "low_effective_samples",
        "metrics": {
            "directional_hit_rate": {"value": 0.512, "ci": [0.4, 0.6]},
            "brier": {"value": 0.611, "ci": None},
        },
    }
    cells = [*snapshot.payload["cells"], cell]
    changed = snapshot.model_copy(update={"payload": {**snapshot.payload, "cells": cells}})
    monkeypatch.setattr(repository, "list_snapshots", lambda **_: [changed])

    text = weekly(repository, tmp_path / "reports")

    [row] = [line for line in text.splitlines() if line.startswith("| quant |")]
    assert "77" in row
    assert "0.512" in row
    assert "0.611" in row
    assert "chưa đủ mẫu" in row


def test_an_empty_week_says_what_is_missing_in_both_languages(
    repository: SqliteRepository, tmp_path: Path
) -> None:
    vi = weekly(repository, tmp_path / "reports", "vi")
    en = weekly(repository, tmp_path / "reports", "en")

    assert "chưa có dự báo đáo hạn" in vi
    assert "Chưa có trạng thái học nào" in vi
    assert "no forecast has matured yet" in en
    assert "There is no learned state yet" in en


@pytest.mark.parametrize("lang", LANGUAGES)
def test_both_reports_end_with_both_disclaimers(
    repository: SqliteRepository, tmp_path: Path, lang: Language
) -> None:
    for text in (
        weekly(repository, tmp_path / "reports", lang),
        review(repository, tmp_path / "reports", lang),
    ):
        assert VIETNAMESE in text
        assert text.rstrip().endswith(ENGLISH)


def test_a_weekly_report_is_replaced_when_the_week_is_written_again(
    repository: SqliteRepository, tmp_path: Path
) -> None:
    weekly(repository, tmp_path)
    weekly(repository, tmp_path)

    assert [item.name for item in (tmp_path / "weekly").iterdir()] == ["2024-W26"]


def test_calibration_rows_match_a_hand_calculation() -> None:
    # 10 dự báo đều có điểm cao nhất 0,6; đúng 7 lần nên ECE = |0,7 − 0,6| = 0,1.
    frame = stable_forecasts(10, seed=1)
    frame["label"] = "UP"
    frame[["p_up", "p_side", "p_down"]] = (0.6, 0.2, 0.2)
    frame["actual"] = ["UP"] * 7 + ["DOWN"] * 3

    [row] = calibration_rows(scored_rows(frame, spec=SPEC))

    assert (row.horizon, row.calibrated, row.n) == ("h5", False, 10)
    assert row.ece == pytest.approx(0.1)
    # Đúng: 0,4² + 0,2² + 0,2² = 0,24; sai (thật là DOWN): 0,6² + 0,2² + 0,8² = 1,04.
    assert row.brier == pytest.approx((7 * 0.24 + 3 * 1.04) / 10)


def test_calibrated_and_uncalibrated_forecasts_are_never_mixed() -> None:
    rows = scored_rows(stable_forecasts(10, seed=1), spec=SPEC)
    mixed = [
        row.model_copy(update={"forecast": row.forecast.model_copy(update={"calibrated": True})})
        if index < 4
        else row
        for index, row in enumerate(rows)
    ]

    assert [(row.calibrated, row.n) for row in calibration_rows(mixed)] == [(False, 6), (True, 4)]


# --- champion–challenger, và dữ liệu dùng chung với trang web -----------------------------------


def fill_challenger(repository: SqliteRepository) -> None:
    fill_ready(repository, champion=SPEC, spec="specUNGVIEN1")


@pytest.mark.parametrize("build", [weekly, review])
def test_both_reports_compare_the_champion_with_each_challenger(
    repository: SqliteRepository, tmp_path: Path, build: Any
) -> None:
    fill_challenger(repository)

    vi, en = (build(repository, tmp_path / "reports", lang) for lang in LANGUAGES)

    assert "Champion và challenger" in vi
    assert "Champion and challengers" in en
    [h5] = [line for line in vi.splitlines() if line.startswith("| `specUNGVIEN1` | h5 |")]
    assert f"| {len(sessions()) - 5}/20 |" in h5
    assert "không hỏng" in vi  # lưu ý của h20


@pytest.mark.parametrize("build", [weekly, review])
def test_without_a_challenger_both_reports_say_so(
    repository: SqliteRepository, tmp_path: Path, build: Any
) -> None:
    assert "Không có challenger nào đang chạy" in build(repository, tmp_path / "reports")


def test_an_older_week_counts_only_results_known_by_then(
    repository: SqliteRepository, tmp_path: Path
) -> None:
    fill_challenger(repository)
    day = date(2024, 5, 31)

    data = weekly_data(
        repository=repository,
        config=learning_config(),
        session=day,
        now=GENERATED_AT,
        current_version=SPEC,
    )

    known = [item for item in sessions() if CALENDAR.add_sessions(item, 5) <= day]
    assert data.comparisons[0].horizons["h5"].sessions == len(known)


def cells(sections: Any) -> list[str]:
    return [
        cell.strip("`")
        for section in sections
        if section.table
        for row in section.table.rows
        for cell in row
    ]


@pytest.mark.parametrize("lang", LANGUAGES)
@pytest.mark.parametrize("kind", ["weekly", "review"])
def test_the_page_has_every_table_cell_of_the_file(
    repository: SqliteRepository, tmp_path: Path, kind: Any, lang: Language
) -> None:
    fill_challenger(repository)
    for number, item in enumerate(refits(3)):
        repository.save_learned_state(item, [event(item.state_id, "created", number)])
    text = {"weekly": weekly, "review": review}[kind](repository, tmp_path / "reports", lang)

    page = periodic_view(
        repository=repository,
        config=learning_config(),
        calendar=CALENDAR,
        now=GENERATED_AT,
        locales=LOCALES,
        lang=lang,
        current_version=SPEC,
        kind=kind,
        day=SESSION,
    )

    found = cells(page.sections)
    assert len(found) > 10
    assert [cell for cell in found if cell not in text] == []
    headings = [line.removeprefix("## ") for line in text.splitlines() if line.startswith("## ")]
    assert {section.title for section in page.sections} == set(headings)


def test_the_page_lists_the_weeks_and_months_that_have_forecasts(
    repository: SqliteRepository,
) -> None:
    fill_challenger(repository)
    arguments: dict[str, Any] = {
        "repository": repository,
        "config": learning_config(),
        "calendar": CALENDAR,
        "now": GENERATED_AT,
        "locales": LOCALES,
        "lang": "vi",
        "current_version": SPEC,
    }

    weeks = periodic_view(**arguments, kind="weekly")
    months = periodic_view(**arguments, kind="review")

    assert (weeks.period, weeks.day) == ("2024-W26", SESSION)
    assert weeks.periods[0] == ("2024-W26", SESSION)
    assert [name for name, _ in months.periods] == ["2024-06", "2024-05", "2024-04"]


def test_the_page_is_empty_without_any_forecast(repository: SqliteRepository) -> None:
    page = periodic_view(
        repository=repository,
        config=learning_config(),
        calendar=CALENDAR,
        now=GENERATED_AT,
        locales=LOCALES,
        lang="vi",
        current_version=SPEC,
        kind="weekly",
    )

    assert (page.day, page.sections, page.periods) == (None, (), ())


# --- đề xuất loại phương pháp --------------------------------------------------------------------


def ablation(**deltas: float | None) -> dict[str, Any]:
    drop = {name: {"balanced_accuracy": {"value": value}} for name, value in deltas.items()}
    return {"horizons": {"h5": {"drop": drop}, "h20": {"drop": drop}}}


def refits(count: int, weight: float = FLOOR) -> list[LearnedState]:
    rest = (1 - weight) / 2
    return [
        spec_state(f"s{number}", date(2024, number, 1), rest, rest, weight)
        for number in range(1, count + 1)
    ]


USELESS = {"trend": 0.02, "momentum": 0.01, "volatility_breakout": -0.01}


def proposed(states: list[LearnedState], found: dict[str, Any] | None) -> list[str]:
    return [
        item.analyzer_id
        for item in removal_findings(states, found, floor=FLOOR)
        if item.reason == "proposed"
    ]


def test_a_method_is_proposed_only_when_both_conditions_hold() -> None:
    assert proposed(refits(3), ablation(**USELESS)) == ["volatility_breakout"]
    # Chỉ một trong hai điều kiện thì không đề xuất.
    assert proposed(refits(2), ablation(**USELESS)) == []
    assert proposed(refits(3), ablation(**{**USELESS, "volatility_breakout": 0.01})) == []
    assert proposed(refits(3, weight=0.1), ablation(**USELESS)) == []


def test_the_refits_at_the_floor_must_be_consecutive_up_to_the_latest() -> None:
    states = refits(4)
    states[2] = spec_state("s3", date(2024, 3, 1), 0.4, 0.4, 0.2)

    assert proposed(states, ablation(**USELESS)) == []


def test_two_refits_of_the_same_cutoff_count_once() -> None:
    states = [*refits(2), spec_state("again", date(2024, 2, 1), 0.49, 0.49, 0.02)]

    assert proposed(states, ablation(**USELESS)) == []


def test_every_horizon_must_be_at_the_floor() -> None:
    states = [
        item.model_copy(update={"params": {**item.params, "h20": params(0.4, 0.4, 0.2)}})
        for item in refits(3)
    ]

    assert proposed(states, ablation(**USELESS)) == []


def test_without_an_ablation_nothing_is_proposed_and_the_reason_is_given() -> None:
    findings = {item.analyzer_id: item for item in removal_findings(refits(3), None, floor=FLOOR)}

    assert findings["volatility_breakout"].reason == "no_ablation"
    assert findings["trend"].reason == "not_at_floor"


def test_an_ablation_value_that_cannot_be_computed_is_not_evidence() -> None:
    found = ablation(**{**USELESS, "volatility_breakout": None})

    assert proposed(refits(3), found) == []


# --- gói tháng ----------------------------------------------------------------------------------


def fill_review(repository: SqliteRepository, *, with_ablation: bool) -> None:
    for number, item in enumerate(refits(3)):
        repository.save_learned_state(item, [event(item.state_id, "created", number)])
        if number < 2:
            repository.save_state_events([event(item.state_id, "superseded", number)])
    repository.create_experiment(
        Experiment(
            experiment_id="thu-quant",
            registered_at=GENERATED_AT,
            hypothesis="quant có ích",
            success_criteria="theo quy tắc",
        )
    )
    repository.save_config_version(
        ConfigVersion(
            config_version="cfg", model_spec_version=SPEC, snapshot={}, first_seen_at=GENERATED_AT
        )
    )
    repository.save_backtest_run(
        BacktestRun(
            run_id=str(uuid.uuid4()),
            experiment_id=EXPLORATION,
            config_version="cfg",
            model_spec_version=SPEC,
            code_version="abc123",
            seed=1,
            data_hash="d" * 64,
            raw_files_until=GENERATED_AT,
            period="2017",
            windows=("2017H1",),
            status="ok",
            result_hash="r" * 64,
            metrics={"ablation": ablation(**USELESS)} if with_ablation else {},
            created_at=GENERATED_AT,
        )
    )


def test_the_review_pack_proposes_removal_and_lists_the_open_work(
    repository: SqliteRepository, tmp_path: Path
) -> None:
    fill_review(repository, with_ablation=True)

    vi, en = (review(repository, tmp_path / "reports", lang) for lang in LANGUAGES)

    [row] = [line for line in vi.splitlines() if line.startswith("| volatility_breakout |")]
    assert "đề xuất loại" in row
    assert "propose removal" in en
    assert "không tự tắt" in vi
    assert "thu-quant" in vi
    assert EXPLORATION not in vi  # thí nghiệm có sẵn, không phải việc cần quyết định
    assert "sa state approve s3" in vi
    assert "20 phiên" in vi


def test_the_review_pack_without_an_ablation_says_why_nothing_is_proposed(
    repository: SqliteRepository, tmp_path: Path
) -> None:
    fill_review(repository, with_ablation=False)

    text = review(repository, tmp_path / "reports")

    assert "Chưa có kết quả ablation" in text
    assert "| đề xuất loại" not in text


def test_the_review_pack_shows_the_open_safe_mode(
    repository: SqliteRepository, tmp_path: Path
) -> None:
    repository.save_safe_mode_event(
        SafeModeEvent(
            kind="enter", actor="system", reason="giá sửa", effective_from=SESSION, at=GENERATED_AT
        )
    )

    text = review(repository, tmp_path / "reports")

    assert "giá sửa" in text
    assert "sa monitor resume" in text


def test_building_the_reports_changes_neither_the_database_nor_the_config(
    repository: SqliteRepository, tmp_path: Path
) -> None:
    fill_review(repository, with_ablation=True)
    before = "\n".join(repository.connection.iterdump())
    settings = learning_config().model_dump()

    weekly(repository, tmp_path / "reports")
    review(repository, tmp_path / "reports")

    assert "\n".join(repository.connection.iterdump()) == before
    assert learning_config().model_dump() == settings
