"""Engine backtest trên dữ liệu giả: trùng với phân tích hằng ngày, song song, cô lập lỗi."""

from collections.abc import Iterator
from datetime import date

import pandas as pd
import pytest

from stock_analysis.backtest.engine import (
    COLUMNS,
    SIGNAL_COLUMNS,
    EngineResult,
    engine_settings,
    run_engine,
    run_signals,
)
from stock_analysis.backtest.holdout import SymbolData, cut_data, cut_table
from stock_analysis.backtest.windows import evaluation_windows
from stock_analysis.cli.composition import build_forecast_model, forecast_model_factory
from stock_analysis.core.models import Instrument, Reason, Signal
from stock_analysis.pipeline.analyze import run_analyze
from tests.helpers.ablation_world import BrokenAnalyzer, DoubleAnalyzer, model_with
from tests.helpers.backtest_world import SYMBOLS, BacktestWorld, calendar, create_backtest_world

ONE_DAY = date(2020, 2, 12)


class EventAnalyzer(DoubleAnalyzer):
    """Luôn nghiêng tăng và khai báo hai sự kiện, để kiểm cột `tags`."""

    id = "events"

    def analyze(self, ctx):
        return [
            Signal(
                symbol=ctx.symbol,
                as_of_date=ctx.as_of,
                analyzer_id=self.id,
                analyzer_version=self.version,
                horizon=horizon,
                direction=1,
                strength=0.5,
                confidence=0.5,
                rationale=(Reason(code="EV", text="sự kiện giả"),),
                metadata={"events": ["hammer", "doji"]},
            )
            for horizon in ctx.horizons
        ]


@pytest.fixture(scope="module")
def world(tmp_path_factory: pytest.TempPathFactory) -> Iterator[BacktestWorld]:
    found = create_backtest_world(tmp_path_factory.mktemp("engine") / "world")
    yield found
    found.repository.close()


def symbol_data(world: BacktestWorld, symbol: str) -> SymbolData:
    [instrument] = [i for i in world.config.universe.symbols if i.symbol == symbol]
    return SymbolData(
        instrument=Instrument.model_validate(instrument.model_dump()),
        bars=world.repository.load_bars(symbol),
        actions=tuple(world.repository.load_actions(symbol)),
    )


def run(world: BacktestWorld, *, workers: int = 1, data: list[SymbolData] | None = None):
    windows = evaluation_windows(world.config.backtest.test_windows, calendar=calendar())
    chosen = [w for w in windows if w.status != "locked"]
    settings = engine_settings(world.config, chosen)
    jobs = data if data is not None else [symbol_data(world, s) for s in SYMBOLS]
    return run_engine(
        forecast_model_factory(world.config),
        [cut_data(job, settings.cutoff) for job in jobs],
        index_bars=cut_table(world.repository.load_index_bars("VNINDEX"), settings.cutoff),
        calendar=calendar(),
        settings=settings,
        workers=workers,
    )


@pytest.fixture(scope="module")
def result(world: BacktestWorld) -> EngineResult:
    return run(world)


def test_every_day_of_the_windows_has_one_row_per_symbol_and_horizon(
    result: EngineResult,
) -> None:
    sessions = calendar().trading_days(date(2020, 1, 1), date(2020, 2, 29))
    rows = result.forecasts

    assert list(rows.columns) == list(COLUMNS)
    assert len(rows) == len(sessions) * len(SYMBOLS) * 2
    keys = list(zip(rows["symbol"], rows["horizon"], rows["as_of_date"], strict=True))
    assert keys == sorted(keys)
    assert set(rows["window_id"]) == {"2020-01", "2020-02"}
    assert [(o.symbol, o.forecasts, o.error) for o in result.outcomes] == [
        ("AAA", 2 * len(sessions), None),
        ("BBB", 2 * len(sessions), None),
    ]


def test_labels_stop_where_the_data_was_cut(result: EngineResult) -> None:
    rows = result.forecasts
    h5 = rows[(rows["symbol"] == "AAA") & (rows["horizon"] == "h5")]

    assert h5["actual"].iloc[-5:].isna().all()
    assert set(h5["actual"].iloc[:-5]) <= {"UP", "SIDEWAYS", "DOWN"}
    assert set(h5["majority"]) <= {"UP", "SIDEWAYS", "DOWN"}
    assert set(h5["buy_hold"]) == {"UP"}
    for prefix in ("climatology", "random"):
        total = h5[[f"{prefix}_up", f"{prefix}_side", f"{prefix}_down"]].sum(axis=1)
        assert total.to_numpy() == pytest.approx(1.0)


def test_a_day_matches_the_daily_analysis(world: BacktestWorld, result: EngineResult) -> None:
    context = world.context()
    run_analyze(
        context.analysis_setup(),
        repository=world.repository,
        calendar=calendar(),
        clock=world.clock,
        manual=context.manual_actions(),
        as_of=ONE_DAY,
    )
    saved = world.repository.load_forecasts(as_of=ONE_DAY)
    rows = result.forecasts[result.forecasts["as_of_date"] == ONE_DAY]
    found = {(r.symbol, r.horizon): r for r in rows.itertuples()}

    assert len(saved) == len(found) == 4
    for forecast in saved:
        row = found[forecast.symbol, forecast.horizon]
        assert (row.p_up, row.p_side, row.p_down) == (
            forecast.p_up,
            forecast.p_side,
            forecast.p_down,
        )
        assert (row.label, row.uncertain, row.confidence, row.agreement) == (
            forecast.label,
            forecast.uncertain,
            forecast.confidence,
            forecast.agreement,
        )
        assert (row.thr, row.ref_close) == (forecast.label_rule.thr, forecast.ref_close)


def test_the_number_of_processes_does_not_change_the_result(
    world: BacktestWorld, result: EngineResult
) -> None:
    parallel = run(world, workers=2)

    pd.testing.assert_frame_equal(parallel.forecasts, result.forecasts)
    assert parallel.outcomes == result.outcomes


def test_one_broken_symbol_does_not_stop_the_others(
    world: BacktestWorld, result: EngineResult
) -> None:
    broken = symbol_data(world, "BBB")
    # Chỉ còn lịch sử từ tháng 11/2019: chưa đủ số nhãn để học.
    short = broken.bars[broken.bars["date"] >= "2019-01-01"].copy()
    short["close"] = short["close"].where(short["date"] >= "2019-11-01", -1.0)
    jobs = [symbol_data(world, "AAA"), SymbolData(broken.instrument, short, ())]

    partial = run(world, data=jobs)

    first, second = partial.outcomes
    assert first.error is None
    assert second.forecasts == 0
    assert second.error is not None
    assert "min_train_sessions" in second.error
    assert set(partial.forecasts["symbol"]) == {"AAA"}
    expected = result.forecasts[result.forecasts["symbol"] == "AAA"].reset_index(drop=True)
    pd.testing.assert_frame_equal(partial.forecasts, expected)


def run_with(world: BacktestWorld, model, *, signals: bool = True, only: bool = False):
    windows = evaluation_windows(world.config.backtest.test_windows, calendar=calendar())
    chosen = [w for w in windows if w.status != "locked"]
    settings = engine_settings(world.config, chosen)
    jobs = [cut_data(symbol_data(world, s), settings.cutoff) for s in SYMBOLS]
    arguments = {
        "index_bars": cut_table(world.repository.load_index_bars("VNINDEX"), settings.cutoff),
        "calendar": calendar(),
        "settings": settings,
    }
    if only:
        return run_signals(lambda: model, jobs, **arguments)
    return run_engine(lambda: model, jobs, record_signals=signals, **arguments)


def test_recorded_signals_have_every_column_and_the_events_as_tags(world: BacktestWorld) -> None:
    model = model_with(world.config, [EventAnalyzer()])

    found = run_with(world, model)

    signals = found.signals
    assert signals is not None
    assert list(signals.columns) == list(SIGNAL_COLUMNS)
    assert {"trend", "momentum", "volatility_breakout", "events"} <= set(signals["analyzer_id"])
    events = signals[signals["analyzer_id"] == "events"]
    assert set(events["tags"]) == {"hammer,doji"}
    other = signals[signals["analyzer_id"] != "events"]
    assert (other["tags"] == "").all()
    # Lợi suất tương lai chỉ có khi đã có phiên đích: h5 thiếu năm ngày cuối.
    h5 = events[(events["symbol"] == "AAA") & (events["horizon"] == "h5")]
    assert h5["fwd_return"].iloc[-5:].isna().all()
    assert h5["fwd_return"].iloc[:-5].notna().all()


def test_recording_signals_is_off_by_default_and_does_not_change_the_forecasts(
    world: BacktestWorld, result: EngineResult
) -> None:
    assert result.signals is None

    recorded = run_with(world, build_forecast_model(world.config))

    assert recorded.signals is not None
    pd.testing.assert_frame_equal(recorded.forecasts, result.forecasts)


def test_run_signals_skips_labels_and_baselines(world: BacktestWorld) -> None:
    broken = symbol_data(world, "BBB")
    short = broken.bars[broken.bars["date"] >= "2019-01-01"].copy()
    short["close"] = short["close"].where(short["date"] >= "2019-11-01", -1.0)
    model = build_forecast_model(world.config)
    windows = evaluation_windows(world.config.backtest.test_windows, calendar=calendar())
    settings = engine_settings(world.config, [w for w in windows if w.status != "locked"])

    found = run_signals(
        lambda: model,
        [symbol_data(world, "AAA"), SymbolData(broken.instrument, short, ())],
        index_bars=cut_table(world.repository.load_index_bars("VNINDEX"), settings.cutoff),
        calendar=calendar(),
        settings=settings,
    )

    assert not hasattr(found, "forecasts")
    assert list(found.signals.columns) == list(SIGNAL_COLUMNS)
    # Chưa đủ nhãn để học chỉ làm hỏng `run_engine`; `run_signals` không cần nhãn học.
    assert [o.error for o in found.outcomes] == [None, None]
    assert set(found.signals["symbol"]) == {"AAA", "BBB"}


def test_a_broken_analyzer_is_isolated_and_reported(world: BacktestWorld) -> None:
    model = model_with(world.config, [BrokenAnalyzer()])

    found = run_with(world, model)

    assert found.signals is not None
    assert "broken" not in set(found.signals["analyzer_id"])
    assert {"trend", "momentum", "volatility_breakout"} <= set(found.signals["analyzer_id"])
    assert all(o.error is not None and "phương pháp broken lỗi" in o.error for o in found.outcomes)


def test_a_symbol_that_can_never_be_analyzed_is_skipped_with_a_reason(
    world: BacktestWorld,
) -> None:
    data = symbol_data(world, "BBB")
    suspended = data.instrument.model_copy(update={"suspended_from": date(2019, 6, 1)})

    found = run(world, data=[SymbolData(suspended, data.bars, data.actions)])

    [outcome] = found.outcomes
    assert (outcome.forecasts, outcome.error) == (0, None)
    assert outcome.skip_reason is not None
    assert "tạm ngừng" in outcome.skip_reason
    assert found.forecasts.empty
    assert list(found.forecasts.columns) == list(COLUMNS)
