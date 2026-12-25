"""Đường tính toán chung từ giá đến dự báo, cho một ngày hoặc một khoảng ngày."""

from dataclasses import replace
from datetime import date

import pytest

from stock_analysis.config.loader import load_config
from stock_analysis.core.forecasting import DayResult, ForecastModel, forecast_days
from stock_analysis.core.models import CorporateAction, Instrument
from stock_analysis.indicators.engine import IndicatorEngine
from stock_analysis.registry import default_registry as registry
from tests.helpers.analysis import price_table
from tests.helpers.bars import sideways
from tests.helpers.indicators import load_builtin_plugins
from tests.helpers.learned import state
from tests.helpers.pipeline_world import ROOT

load_builtin_plugins()
CONFIG = load_config(base_dir=ROOT, env={})
BARS = price_table(sideways(400))
DATES = [day.date() for day in BARS["date"]]
MBB = Instrument(symbol="MBB", exchange="HOSE", sector="bank")
ACTIONS = [
    CorporateAction(
        symbol="MBB", ex_date=DATES[300], type="cash_dividend", amount=500.0, source="manual"
    )
]
HISTORY_START = DATES[0]


def model() -> ForecastModel:
    analyzers = [
        registry.create("analyzer", item.id, item.params)
        for item in CONFIG.analyzers
        if item.enabled
    ]
    aggregator = registry.create("aggregator", CONFIG.aggregator.id, CONFIG.aggregator.params)
    return ForecastModel(
        analyzers=tuple(analyzers),
        weights={item.id: item.weight for item in CONFIG.analyzers},
        aggregator=aggregator,
        settings=CONFIG.aggregator,
        labels=CONFIG.labels,
        indicators=IndicatorEngine(CONFIG.indicators),
    )


def run(days: list[date], **changes: object) -> list[DayResult]:
    arguments: dict[str, object] = {
        "instrument": MBB,
        "bars": BARS,
        "actions": ACTIONS,
        "index_bars": BARS,
        "min_history_sessions": 250,
        "history_start": HISTORY_START,
    }
    return list(forecast_days(model(), days=days, **{**arguments, **changes}))  # type: ignore[arg-type]  # **dict có kiểu rộng


def test_one_day_and_a_range_give_the_same_result() -> None:
    days = [DATES[260], DATES[299], DATES[300], DATES[399]]

    together = run(days)
    alone = [run([day])[0] for day in days]

    assert [result.as_of for result in together] == days
    assert together == alone


def test_every_analyzed_day_has_both_horizons() -> None:
    [result] = run([DATES[350]])

    assert result.skip_reasons == ()
    assert [f.horizon for f in result.forecasts] == ["h5", "h20"]
    assert {s.analyzer_id for s in result.signals} == {"trend", "momentum", "volatility_breakout"}
    assert len(result.signals) == 6
    assert result.analyzer_errors == {}
    for item in result.forecasts:
        assert item.ref_close == BARS["close"].iloc[350]
        assert item.data_cutoff == DATES[350]
        assert item.label_rule.thr is not None
        assert item.label_rule.thr > 0
        assert item.label_rule.horizon_sessions == CONFIG.labels.horizons[item.horizon]
        assert len(item.contributions) == 3
        assert all(level < item.ref_close for level in item.key_levels.supports)


def test_a_day_without_enough_history_or_price_gives_the_reason() -> None:
    missing = date(2030, 1, 1)

    early, absent = run([missing, DATES[100]])

    assert early.as_of == DATES[100]
    assert early.forecasts == ()
    assert "Chưa đủ lịch sử" in early.skip_reasons[0]
    assert absent.forecasts == ()
    assert any("không có giá" in r for r in absent.skip_reasons)


def test_a_suspended_symbol_is_skipped() -> None:
    suspended = MBB.model_copy(update={"suspended_from": DATES[320]})

    before, after = run([DATES[319], DATES[320]], instrument=suspended)

    assert before.forecasts
    assert after.forecasts == ()
    assert "tạm ngừng" in after.skip_reasons[0]


def test_prices_before_history_start_are_not_read() -> None:
    [result] = run([DATES[399]], history_start=DATES[200])

    assert result.forecasts == ()
    assert "200 phiên" in result.skip_reasons[0]


def test_an_event_after_the_day_changes_nothing() -> None:
    day = DATES[280]

    [with_future] = run([day])
    [without] = run([day], actions=[])

    assert with_future == without


def test_each_horizon_uses_its_own_learned_weights() -> None:
    learned = state("learned")
    [plain] = run([DATES[350]])
    [result] = forecast_days(
        replace(model(), learned=learned),
        instrument=MBB,
        bars=BARS,
        actions=ACTIONS,
        index_bars=BARS,
        days=[DATES[350]],
        min_history_sessions=250,
        history_start=HISTORY_START,
    )

    assert result.signals == plain.signals
    for item in result.forecasts:
        expected = learned.params[item.horizon].weights
        assert {c.analyzer_id: c.weight for c in item.contributions} == expected
        assert item.learned_state_version == "learned"
        assert item.calibrated == (item.horizon == "h5")
    assert all(c.weight == 1.0 for f in plain.forecasts for c in f.contributions)
    assert all(f.learned_state_version is None and not f.calibrated for f in plain.forecasts)


def test_a_fixed_threshold_comes_from_the_configuration() -> None:
    fixed = CONFIG.labels.model_copy(update={"method": "fixed"})
    changed = model()
    [result] = forecast_days(
        ForecastModel(**{**changed.__dict__, "labels": fixed}),
        instrument=MBB,
        bars=BARS,
        actions=[],
        index_bars=BARS,
        days=[DATES[399]],
        min_history_sessions=250,
        history_start=HISTORY_START,
    )

    assert [f.label_rule.thr for f in result.forecasts] == pytest.approx([0.03, 0.06])
