"""Backtest có phương pháp học máy: huấn luyện theo mốc rồi mới tạo tín hiệu (spec 003, US2)."""

from dataclasses import replace
from datetime import date
from typing import Any

import numpy as np
import pandas as pd
import pytest

from stock_analysis.backtest import engine, ml_training
from stock_analysis.backtest.comparison import HorizonComparison, compare, with_brier
from stock_analysis.backtest.engine import EngineResult, engine_settings, run_engine
from stock_analysis.backtest.holdout import SymbolData
from stock_analysis.backtest.label_series import symbol_label_codes
from stock_analysis.backtest.windows import evaluation_windows
from stock_analysis.cli.composition import forecast_model_factory, load_builtin_plugins
from stock_analysis.config.overlay import apply_overlay
from stock_analysis.config.schema import AppConfig
from stock_analysis.core.errors import StockAnalysisError
from stock_analysis.core.linear_model import predict
from stock_analysis.core.ml_features import latest_features
from stock_analysis.core.models import Instrument
from tests.helpers.backtest_world import calendar, create_backtest_world
from tests.helpers.ml_world import price_bars

START = date(2016, 1, 1)
DAYS = calendar().trading_days(START, date(2020, 6, 30))
LOCKED = [(date(2020, 1, 1), date(2020, 6, 30))]
EVERY = 40
ML: dict[str, Any] = {
    "analyzers": [
        {
            "id": "ml_trend",
            "enabled": True,
            "weight": 1.0,
            "params": {
                "min_train_sessions": 200,
                "calibration_sessions": 100,
                "min_class_samples": 20,
            },
        }
    ],
    "learning": {"enabled": True, "refit_every": EVERY},
}


@pytest.fixture(scope="module")
def base(tmp_path_factory: pytest.TempPathFactory) -> AppConfig:
    load_builtin_plugins()
    world = create_backtest_world(tmp_path_factory.mktemp("ml") / "world")
    world.reload(
        analysis={"history_start": START},
        backtest={
            "test_windows": {
                "first": date(2018, 7, 1),
                "last": date(2020, 6, 30),
                "length_months": 6,
                "locked_from": date(2020, 1, 1),
            }
        },
    )
    world.repository.close()
    return world.config


def prices(*, predictable: bool = True) -> list[SymbolData]:
    return [
        SymbolData(
            Instrument(symbol=name, exchange="HOSE", sector="bank", is_vn30=True),
            price_bars(DAYS, seed, predictable=predictable).assign(derived=False),
            (),
        )
        for seed, name in enumerate(("AAA", "BBB", "CCC"), start=11)
    ]


INDEX = price_bars(DAYS, 7, predictable=False)


def run(config: AppConfig, data: list[SymbolData], *, workers: int = 1) -> EngineResult:
    windows = evaluation_windows(config.backtest.test_windows, calendar=calendar(), opened=[])
    settings = engine_settings(
        config, [item for item in windows if item.status != "locked"], locked=LOCKED
    )
    result = run_engine(
        forecast_model_factory(config),
        data,
        index_bars=INDEX,
        calendar=calendar(),
        settings=settings,
        workers=workers,
        record_signals=True,
    )
    assert [item.error for item in result.outcomes] == [None] * len(data)
    return result


@pytest.fixture(scope="module")
def learned(base: AppConfig) -> EngineResult:
    return run(apply_overlay(base, ML), prices())


def against_climatology(forecasts: pd.DataFrame) -> dict[str, HorizonComparison]:
    plain = forecasts.assign(
        **{f"p_{name}": forecasts[f"climatology_{name}"] for name in ("up", "side", "down")}
    )
    return compare(
        with_brier(plain),
        with_brier(forecasts),
        horizons={"h5": 5, "h20": 20},
        threshold=0.05,
        samples=1000,
        seed=3,
        confidence=0.95,
        block_multiple=4,
    )


def test_each_day_uses_the_model_of_the_latest_cutoff_before_it(learned: EngineResult) -> None:
    assert learned.trained is not None
    assert learned.signals is not None
    cutoffs = sorted(learned.trained.outcomes)
    numbers = [DAYS.index(day) for day in cutoffs]
    assert set(np.diff(numbers)) == {EVERY}
    schedule, checked = learned.trained.schedule, set()
    data = {item.instrument.symbol: item.bars for item in prices()}
    for row in learned.signals.iloc[::97].itertuples():
        day = pd.Timestamp(row.as_of_date)
        model = schedule.at(day.date())[row.horizon]
        assert model.cutoff == max(item for item in cutoffs if item <= day.date())
        bars = data[row.symbol]
        features = latest_features(bars[bars["date"] <= day], INDEX[INDEX["date"] <= day])
        assert features is not None
        assert predict(model, features) == pytest.approx((row.p_up, row.p_side, row.p_down))
        checked.add(model.cutoff)
    assert len(checked) > 3


def test_no_model_learns_from_a_locked_window_or_an_unknown_label(learned: EngineResult) -> None:
    assert learned.trained is not None
    for cutoff, found in learned.trained.outcomes.items():
        for name, ahead in (("h5", 5), ("h20", 20)):
            model = found[name].model
            if model is not None:
                last = DAYS.index(model.calibrated[1]) + ahead
                assert last <= DAYS.index(cutoff) - 20
                assert DAYS[last] < LOCKED[0][0]


def test_a_planted_signal_beats_the_baseline(learned: EngineResult) -> None:
    found = against_climatology(learned.forecasts)

    assert found["h5"].improvement is not None
    assert found["h5"].improvement > 0
    assert found["h5"].p is not None
    assert found["h5"].p < 0.05


def test_shuffled_labels_are_not_significantly_better(
    base: AppConfig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Dùng giá bước ngẫu nhiên: chuỗi có đợt xu hướng dài làm tần suất nhãn của từng mã lệch hẳn
    nhau, khi đó chỉ gộp các mã lại đã hơn baseline mà không cần học gì."""
    real = symbol_label_codes
    rng = np.random.default_rng(4)

    def shuffled(*args: Any, **kwargs: Any) -> Any:
        series = real(*args, **kwargs)
        codes = {}
        for name, values in series.codes.items():
            mixed = values.copy()
            mixed[values >= 0] = rng.permutation(values[values >= 0])
            codes[name] = mixed
        return replace(series, codes=codes)

    monkeypatch.setattr(ml_training, "symbol_label_codes", shuffled)

    result = run(apply_overlay(base, ML), prices(predictable=False))

    for item in against_climatology(result.forecasts).values():
        assert item.p is None or item.p >= 0.05


def test_the_number_of_processes_changes_nothing(base: AppConfig, learned: EngineResult) -> None:
    several = run(apply_overlay(base, ML), prices(), workers=3)

    pd.testing.assert_frame_equal(several.forecasts, learned.forecasts)
    assert several.signals is not None
    assert learned.signals is not None
    pd.testing.assert_frame_equal(several.signals, learned.signals)


def test_without_a_learned_method_nothing_is_trained(
    base: AppConfig, monkeypatch: pytest.MonkeyPatch
) -> None:
    def refuse(*args: Any, **kwargs: Any) -> None:
        raise AssertionError("không được huấn luyện")

    monkeypatch.setattr(engine, "training_data", refuse)

    assert run(base, prices()[:1]).trained is None


def test_training_without_knowing_the_locked_windows_is_refused(base: AppConfig) -> None:
    config = apply_overlay(base, ML)
    windows = evaluation_windows(config.backtest.test_windows, calendar=calendar(), opened=[])

    with pytest.raises(StockAnalysisError, match="cửa sổ khóa"):
        run_engine(
            forecast_model_factory(config),
            prices()[:1],
            index_bars=INDEX,
            calendar=calendar(),
            settings=engine_settings(config, [windows[0]]),
        )
