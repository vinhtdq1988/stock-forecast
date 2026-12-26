"""`run_evaluate` end-to-end trên dữ liệu giả: chấm lần đầu, chạy lại, chờ dữ liệu, nghi vấn."""

from collections.abc import Iterator
from datetime import date, datetime, time
from pathlib import Path
from typing import Any

import pandas as pd
import pytest

from stock_analysis.backtest.baselines import BASELINES
from stock_analysis.core import run_context
from stock_analysis.core.models import Experiment, QualityIssue
from stock_analysis.pipeline import evaluate as evaluate_module
from stock_analysis.pipeline.analyze import run_analyze
from stock_analysis.reporting import disclaimer
from tests.helpers.backtest_world import NOW, BacktestWorld
from tests.helpers.clock import VIETNAM
from tests.helpers.evaluation_world import (
    FORECAST_DAYS,
    analyze_day,
    build_template,
    copy_world,
    count,
    evaluate,
    quality_run_id,
    revise_close,
)

EARLY, MIDDLE, LATE = FORECAST_DAYS[0], FORECAST_DAYS[1], FORECAST_DAYS[3]
# Hai mã, ba phiên đã đáo hạn, hai khung; phiên cuối chưa đáo hạn khung nào.
MATURE, PENDING = 12, 4


@pytest.fixture(scope="module")
def template(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return build_template(tmp_path_factory.mktemp("evaluate") / "template")


@pytest.fixture
def world(template: Path, tmp_path: Path) -> Iterator[BacktestWorld]:
    found = copy_world(template, tmp_path / "world")
    yield found
    found.repository.close()


def key_of(world: BacktestWorld) -> dict[str, tuple[str, date, str]]:
    """`forecast_id` → (mã, ngày dự báo, khung)."""
    return {
        f.forecast_id or "": (f.symbol, f.as_of_date, f.horizon)
        for f in world.repository.load_forecasts()
    }


def status_by_key(world: BacktestWorld) -> dict[tuple[str, date, str], str]:
    keys = key_of(world)
    return {keys[o.forecast_id]: o.status for o in world.repository.load_outcomes()}


def scoring_keys(world: BacktestWorld) -> set[tuple[str, date, str]]:
    keys = key_of(world)
    return {keys[o.forecast_id] for o in world.repository.load_outcomes(scoring_only=True)}


# --- T045: chạy lần đầu ---


def test_the_first_run_scores_every_mature_forecast_with_five_baselines(
    world: BacktestWorld,
) -> None:
    result = evaluate(world)

    forecasts = world.repository.load_forecasts()
    assert len(forecasts) == MATURE + PENDING
    outcomes = {o.forecast_id: o for o in world.repository.load_outcomes()}
    assert set(outcomes) == {f.forecast_id for f in forecasts if f.as_of_date != LATE}
    for outcome in outcomes.values():
        assert outcome.status == "ok"
        assert outcome.run_id == result.run_id
        assert outcome.code_version
        baselines = world.repository.load_baseline_outcomes(outcome.outcome_id or "")
        assert sorted(b.baseline for b in baselines) == sorted(BASELINES)
        assert len(world.repository.load_signal_outcomes(outcome.outcome_id or "")) == 3
    assert (result.scored, result.pending) == (MATURE, PENDING)
    assert (result.unevaluable, result.suspect, result.superseded) == (0, 0, 0)


def shadow_day(world: BacktestWorld, day: date) -> None:
    """Dự báo challenger của `day`, tạo ngay tối hôm đó. File phủ không đổi xác suất."""
    world.clock.set(datetime.combine(day, time(20, 0), tzinfo=VIETNAM))
    run_context.start_run()
    context = world.context().with_overlay({"aggregator": {"p_min": 0.5}})
    world.repository.create_experiment(
        Experiment(experiment_id="thu", registered_at=NOW, hypothesis="h", success_criteria="c")
    )
    run_analyze(
        context.analysis_setup(),
        repository=world.repository,
        calendar=context.calendar,
        clock=world.clock,
        manual=context.manual_actions(),
        as_of=day,
        role="challenger",
        experiment_id="thu",
        step="challenger:thu",
    )
    world.clock.set(NOW)


def test_challengers_are_scored_like_the_champion_but_not_counted(world: BacktestWorld) -> None:
    shadow_day(world, EARLY)

    result = evaluate(world)

    assert (result.scored, result.pending) == (MATURE, PENDING)
    repository = world.repository
    mine = repository.load_forecasts(role="challenger")
    outcomes = {o.forecast_id: o for o in repository.load_outcomes(role=None)}
    champion = {(f.symbol, f.horizon): f for f in repository.load_forecasts(as_of=EARLY)}
    assert len(mine) == 4
    for forecast in mine:
        found = outcomes[forecast.forecast_id or ""]
        other = outcomes[champion[forecast.symbol, forecast.horizon].forecast_id or ""]
        assert (found.status, found.actual, found.thr) == ("ok", other.actual, other.thr)
        assert found.brier == pytest.approx(other.brier)
        assert len(repository.load_baseline_outcomes(found.outcome_id or "")) == len(BASELINES)

    before = count(world, "forecast_outcomes")
    evaluate(world)
    assert count(world, "forecast_outcomes") == before


def test_a_challenger_that_cannot_be_scored_does_not_fail_the_champion(
    world: BacktestWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    shadow_day(world, EARLY)
    original = evaluate_module.score_forecast

    def broken(forecast: Any, *args: Any, **kwargs: Any) -> Any:
        if forecast.role == "challenger":
            raise RuntimeError("hỏng")
        return original(forecast, *args, **kwargs)

    monkeypatch.setattr(evaluate_module, "score_forecast", broken)

    result = evaluate(world)

    assert (result.failed, result.scored) == ([], MATURE)
    assert world.repository.load_outcomes(role="challenger") == []
    assert any("challenger" in text for text in result.warnings)


def test_a_forecast_not_yet_mature_has_no_outcome_and_is_listed_with_a_reason(
    world: BacktestWorld,
) -> None:
    result = evaluate(world)

    waiting = {f.forecast_id for f in world.repository.load_forecasts(as_of=LATE)}
    assert waiting.isdisjoint({o.forecast_id for o in world.repository.load_outcomes()})
    pending = [p for item in result.symbols for p in item.pending]
    assert {p.forecast_id for p in pending} == waiting
    assert all("chưa đáo hạn" in p.reason for p in pending)


def test_the_outcome_matches_the_stored_forecast_and_prices(world: BacktestWorld) -> None:
    evaluate(world)
    [forecast] = [
        f for f in world.repository.load_forecasts(symbol="AAA", as_of=EARLY) if f.horizon == "h5"
    ]
    [outcome] = world.repository.load_outcomes(forecast_id=forecast.forecast_id)
    bars = world.repository.load_bars("AAA").set_index("date")["close"]

    target = outcome.target_date
    assert target == date(2020, 2, 10)  # phiên thứ 5 sau 03/02/2020
    assert outcome.period_return == pytest.approx(
        bars[pd.Timestamp(target)] / bars[pd.Timestamp(EARLY)] - 1
    )
    assert outcome.thr == forecast.label_rule.thr
    assert outcome.hit == (forecast.label == outcome.actual)


def test_a_report_is_written_with_the_disclaimer(world: BacktestWorld) -> None:
    result = evaluate(world)

    assert result.report_path == world.directory / "reports" / "evaluation" / f"{result.run_id}.md"
    assert result.report_path is not None
    text = result.report_path.read_text(encoding="utf-8")
    assert disclaimer.VIETNAMESE in text
    assert "AAA" in text


# --- T046: chạy lại cùng ngày ---


def test_running_twice_on_the_same_day_adds_nothing(world: BacktestWorld) -> None:
    evaluate(world)
    tables = ("forecast_outcomes", "signal_outcomes", "baseline_outcomes")
    before = [count(world, table) for table in tables]

    second = evaluate(world)

    assert [count(world, table) for table in tables] == before
    assert (second.scored, second.superseded, second.pending) == (0, 0, PENDING)


# --- T047: chờ dữ liệu ---


class TruncatedBars:
    """Kho dữ liệu mà một mã chưa nạp giá sau ngày `last`."""

    def __init__(self, inner: Any, symbol: str, last: date) -> None:
        self._inner, self._symbol, self._last = inner, symbol, last

    def __getattr__(self, name: str) -> Any:
        return getattr(self._inner, name)

    def load_bars(self, symbol: str) -> pd.DataFrame:
        bars: pd.DataFrame = self._inner.load_bars(symbol)
        if symbol != self._symbol:
            return bars
        return bars[bars["date"] <= pd.Timestamp(self._last)]


def test_a_symbol_without_prices_from_the_target_day_waits_and_is_scored_later(
    world: BacktestWorld,
) -> None:
    proxy = TruncatedBars(world.repository, "BBB", date(2020, 2, 14))

    first = evaluate(world, repository=proxy)

    keys = key_of(world)
    scored_bbb = {keys[o.forecast_id] for o in world.repository.load_outcomes()} & {
        k for k in keys.values() if k[0] == "BBB"
    }
    assert scored_bbb == {("BBB", EARLY, "h5")}  # chỉ khung có ngày đích 10/02
    waiting = [p for item in first.symbols for p in item.pending if p.symbol == "BBB"]
    assert any("chưa có giá" in p.reason for p in waiting)
    assert len(waiting) == 7  # 5 dự báo đã đủ phiên nhưng thiếu giá, và 2 dự báo ngày 28/04

    second = evaluate(world)

    assert second.scored == MATURE - first.scored
    assert len(world.repository.load_outcomes()) == MATURE
    assert count(world, "forecast_outcomes") == MATURE


# --- T048: không đưa vào thống kê chính ---


def test_a_suspended_symbol_is_unevaluable_and_leaves_the_main_statistics(
    world: BacktestWorld,
) -> None:
    symbols = [item.model_dump(mode="json") for item in world.config.universe.symbols]
    for item in symbols:
        if item["symbol"] == "BBB":
            item["suspended_from"] = date(2020, 2, 10)
    world.reload(universe={"symbols": symbols})

    result = evaluate(world)

    statuses = status_by_key(world)
    assert {s for k, s in statuses.items() if k[0] == "BBB"} == {"unevaluable"}
    assert {s for k, s in statuses.items() if k[0] == "AAA"} == {"ok"}
    assert result.unevaluable == MATURE // 2
    assert {k[0] for k in scoring_keys(world)} == {"AAA"}
    reasons = {o.reason for o in world.repository.load_outcomes() if o.status != "ok"}
    assert all("tạm ngừng" in (reason or "") for reason in reasons)


def test_a_revised_close_on_the_forecast_day_makes_the_outcome_suspect(
    world: BacktestWorld,
) -> None:
    revise_close(world, "AAA", MIDDLE, 1.02)

    result = evaluate(world)

    statuses = status_by_key(world)
    assert {k for k, s in statuses.items() if s == "suspect"} == {
        ("AAA", EARLY, "h20"),  # ngày bị sửa nằm giữa khoảng chờ của dự báo này
        ("AAA", MIDDLE, "h5"),
        ("AAA", MIDDLE, "h20"),
    }
    assert result.suspect == 3
    assert ("AAA", MIDDLE, "h5") not in scoring_keys(world)
    assert ("AAA", EARLY, "h5") in scoring_keys(world)


def test_a_price_jump_inside_the_waiting_period_makes_the_outcome_suspect(
    world: BacktestWorld,
) -> None:
    world.repository.save_issues(
        [
            QualityIssue(
                run_id=quality_run_id(world, "AAA"),
                symbol="AAA",
                date=date(2020, 2, 14),
                rule="Q_PRICE_JUMP",
                severity="WARN",
                message="nhảy giá",
            )
        ]
    )

    evaluate(world)

    statuses = status_by_key(world)
    assert {k for k, s in statuses.items() if s == "suspect"} == {
        ("AAA", EARLY, "h20"),
        ("AAA", MIDDLE, "h5"),
        ("AAA", MIDDLE, "h20"),
    }
    assert scoring_keys(world).isdisjoint({k for k, s in statuses.items() if s == "suspect"})
    reasons = {o.reason for o in world.repository.load_outcomes() if o.status == "suspect"}
    assert all("Q_PRICE_JUMP" in (reason or "") for reason in reasons)


# --- T049: chấm lại ---


def test_rescoring_after_a_data_change_keeps_the_old_rows_and_links_the_new_ones(
    world: BacktestWorld,
) -> None:
    evaluate(world)
    before = world.repository.load_outcomes(history=True)
    revise_close(world, "AAA", date(2020, 2, 14), 1.03)

    result = evaluate(world, rescore=True)

    history = world.repository.load_outcomes(history=True)
    assert result.superseded == len(history) - len(before) == 5
    assert history[: len(before)] == before  # dòng cũ còn nguyên
    new = [o for o in history if o.supersedes is not None]
    old_ids = {o.outcome_id: o for o in before}
    for outcome in new:
        replaced = old_ids[outcome.supersedes]
        assert replaced.forecast_id == outcome.forecast_id
        assert (
            replaced.data_snapshot["data_fingerprint"] != outcome.data_snapshot["data_fingerprint"]
        )
    assert len(world.repository.load_outcomes()) == MATURE
    assert {key_of(world)[o.forecast_id][0] for o in new} == {"AAA"}


def test_rescoring_without_a_change_writes_nothing(world: BacktestWorld) -> None:
    evaluate(world)
    before = count(world, "forecast_outcomes")

    result = evaluate(world, rescore=True)

    assert result.superseded == 0
    assert count(world, "forecast_outcomes") == before


# --- T050: nhiều bản dự báo cùng khóa ---


def test_three_forecasts_of_the_same_key_are_all_scored_but_only_the_first_is_counted(
    world: BacktestWorld,
) -> None:
    for hour in (21, 22):
        analyze_day(world, MIDDLE, at=datetime(2020, 2, 12, hour, tzinfo=VIETNAM))
    same = [
        f for f in world.repository.load_forecasts(symbol="AAA", as_of=MIDDLE) if f.horizon == "h5"
    ]
    assert len(same) == 3

    evaluate(world)

    scored = {o.forecast_id for o in world.repository.load_outcomes()}
    assert {f.forecast_id for f in same} <= scored
    counted = [
        o.forecast_id
        for o in world.repository.load_outcomes(scoring_only=True)
        if o.forecast_id in {f.forecast_id for f in same}
    ]
    assert counted == [same[0].forecast_id]  # bản tạo sớm nhất


# --- T051: cô lập lỗi theo mã ---


def test_one_failing_symbol_does_not_stop_the_others(
    world: BacktestWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    real = evaluate_module.score_forecast

    def flaky(forecast: Any, *args: Any, **kwargs: Any) -> Any:
        if forecast.symbol == "BBB":
            raise RuntimeError("hỏng giữa chừng")
        return real(forecast, *args, **kwargs)

    monkeypatch.setattr(evaluate_module, "score_forecast", flaky)

    result = evaluate(world)

    assert {k[0] for k in status_by_key(world)} == {"AAA"}
    runs = world.repository.list_runs(run_id=result.run_id, step="evaluate")
    assert sorted((r.symbol, r.status) for r in runs) == [("AAA", "ok"), ("BBB", "failed")]
    [failed] = [r for r in runs if r.symbol == "BBB"]
    assert "hỏng giữa chừng" in (failed.message or "")
    assert [(i.symbol, i.status) for i in result.symbols] == [("AAA", "ok"), ("BBB", "failed")]
    assert result.symbols[1].error is not None

    monkeypatch.undo()
    later = evaluate(world)

    assert later.scored == MATURE // 2
    assert count(world, "forecast_outcomes") == MATURE
