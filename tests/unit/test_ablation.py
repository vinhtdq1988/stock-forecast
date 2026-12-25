"""Ablation: gộp lại tín hiệu đã ghi, đo đóng góp từng phương pháp, tương quan và xếp hạng.

Các ví dụ nhỏ có đáp án tính tay; riêng việc gộp lại so với engine thật dùng dữ liệu giả của
`backtest_world`.
"""

import math
from collections.abc import Iterator, Mapping, Sequence
from datetime import date, timedelta

import numpy as np
import pandas as pd
import pytest

from stock_analysis.backtest.ablation import (
    contributions,
    rank,
    recombine,
    replay_signals,
    signal_correlation,
)
from stock_analysis.backtest.engine import (
    SIGNAL_COLUMNS,
    EngineResult,
    engine_settings,
    run_engine,
)
from stock_analysis.backtest.holdout import SymbolData, cut_data, cut_table
from stock_analysis.backtest.windows import evaluation_windows
from stock_analysis.cli.composition import (
    build_forecast_model,
    forecast_model_factory,
    load_builtin_plugins,
)
from stock_analysis.config.schema import AggregatorConfig, BootstrapConfig, SignificanceConfig
from stock_analysis.core.models import Combination, Instrument, Signal
from stock_analysis.core.ports import Aggregator
from stock_analysis.registry import default_registry
from tests.helpers.backtest_world import SYMBOLS, BacktestWorld, calendar, create_backtest_world

AGGREGATOR = AggregatorConfig(
    id="weighted_vote",
    params={},
    min_signals=1,
    p_min=0.4,
    agreement_min=0.0,
    key_level_merge_pct=0.01,
    max_key_levels=3,
)
BOOTSTRAP = BootstrapConfig(samples=199, block_multiple=4, confidence=0.9)
SIGNIFICANCE = SignificanceConfig(
    alpha=0.05, correction="holm", min_occurrences=30, permutations=99
)
SESSIONS = {"h5": 5}


def aggregator() -> Aggregator:
    load_builtin_plugins()
    created: Aggregator = default_registry.create("aggregator", "weighted_vote", {})
    return created


# --- Replay và recombine so với engine thật ----------------------------------------------


@pytest.fixture(scope="module")
def world(tmp_path_factory: pytest.TempPathFactory) -> Iterator[BacktestWorld]:
    found = create_backtest_world(tmp_path_factory.mktemp("ablation") / "world")
    yield found
    found.repository.close()


@pytest.fixture(scope="module")
def engine(world: BacktestWorld) -> EngineResult:
    windows = evaluation_windows(world.config.backtest.test_windows, calendar=calendar())
    settings = engine_settings(world.config, [w for w in windows if w.status != "locked"])
    jobs = []
    for symbol in SYMBOLS:
        [instrument] = [i for i in world.config.universe.symbols if i.symbol == symbol]
        jobs.append(
            cut_data(
                SymbolData(
                    instrument=Instrument.model_validate(instrument.model_dump()),
                    bars=world.repository.load_bars(symbol),
                    actions=tuple(world.repository.load_actions(symbol)),
                ),
                settings.cutoff,
            )
        )
    return run_engine(
        forecast_model_factory(world.config),
        jobs,
        index_bars=cut_table(world.repository.load_index_bars("VNINDEX"), settings.cutoff),
        calendar=calendar(),
        settings=settings,
        record_signals=True,
    )


def test_recombining_every_analyzer_gives_the_engine_forecast_column_by_column(
    world: BacktestWorld, engine: EngineResult
) -> None:
    assert engine.signals is not None
    model = build_forecast_model(world.config)

    found = recombine(
        engine.forecasts,
        replay_signals(engine.signals),
        aggregator=model.aggregator,
        weights=model.weights,
        settings=model.settings,
    )

    expected = engine.forecasts
    assert len(found) == len(expected)
    for column in ("p_up", "p_side", "p_down", "confidence", "agreement"):
        assert found[column].to_numpy() == pytest.approx(expected[column].to_numpy(), abs=1e-12)
    assert list(found["label"]) == list(expected["label"])
    assert list(found["uncertain"]) == list(expected["uncertain"])


def test_recombine_calls_the_real_aggregator(engine: EngineResult, world: BacktestWorld) -> None:
    assert engine.signals is not None
    calls: list[int] = []
    real = build_forecast_model(world.config).aggregator

    class Spy:
        id = real.id
        version = real.version
        Params = real.Params

        def combine(self, signals: Sequence[Signal], weights: Mapping[str, float]) -> Combination:
            calls.append(len(signals))
            return real.combine(signals, weights)

    model = build_forecast_model(world.config)
    recombine(
        engine.forecasts.head(6),
        replay_signals(engine.signals),
        aggregator=Spy(),
        weights=model.weights,
        settings=model.settings,
    )

    assert len(calls) == 6


def test_replay_gives_back_the_values_of_every_signal_column(engine: EngineResult) -> None:
    assert engine.signals is not None
    replayed = replay_signals(engine.signals)

    assert sum(len(found) for found in replayed.values()) == len(engine.signals)
    row = engine.signals.iloc[0]
    [first] = [
        s
        for s in replayed[row["symbol"], row["horizon"], row["as_of_date"]]
        if s.analyzer_id == row["analyzer_id"]
    ]
    assert (first.direction, first.strength, first.confidence) == (
        row["direction"],
        row["strength"],
        row["confidence"],
    )
    assert list(engine.signals.columns) == list(SIGNAL_COLUMNS)


# --- Ví dụ tính tay ----------------------------------------------------------------------


def days(count: int) -> list[date]:
    return [date(2020, 1, 6) + timedelta(days=i) for i in range(count)]


def example(*, bad_weight: float, good_weight: float):
    """1 mã, 8 ngày, nhãn thật xen kẽ tăng và giảm.

    `good` luôn nói đúng nhãn, `bad` luôn nói ngược, cả hai với độ mạnh và độ tin cậy bằng 1
    (tín hiệu một-nóng). Ngày tăng: điểm gộp = (good, bad) = (tăng, giảm) theo trọng số.
    """
    labels = ["UP", "DOWN"] * 4
    forecasts = pd.DataFrame(
        {
            "symbol": "AAA",
            "horizon": "h5",
            "as_of_date": days(8),
            "actual": labels,
        }
    )
    rows = []
    for day, label in zip(days(8), labels, strict=True):
        right = 1 if label == "UP" else -1
        for analyzer, direction in (("good", right), ("bad", -right)):
            rows.append(
                {
                    "symbol": "AAA",
                    "horizon": "h5",
                    "as_of_date": day,
                    "analyzer_id": analyzer,
                    "direction": direction,
                    "strength": 1.0,
                    "confidence": 1.0,
                    "p_up": math.nan,
                    "p_side": math.nan,
                    "p_down": math.nan,
                    "tags": "",
                    "fwd_return": 0.0,
                }
            )
    return (
        forecasts,
        pd.DataFrame(rows, columns=list(SIGNAL_COLUMNS)),
        {
            "good": good_weight,
            "bad": bad_weight,
        },
    )


def measure(forecasts: pd.DataFrame, signals: pd.DataFrame, weights: dict[str, float]) -> dict:
    return contributions(
        forecasts,
        signals,
        aggregator=aggregator(),
        weights=weights,
        settings=AGGREGATOR,
        horizon_sessions=SESSIONS,
        bootstrap=BOOTSTRAP,
        significance=SIGNIFICANCE,
        seed=7,
    )


def test_a_method_that_always_says_the_opposite_is_negative_and_clearly_negative() -> None:
    # Ngày tăng: tăng = 1/3, giảm = 2/3 (bad nặng gấp đôi) → dự báo giảm, sai cả 8 ngày.
    found = measure(*example(bad_weight=2.0, good_weight=1.0))["horizons"]["h5"]

    assert found["full"]["balanced_accuracy"] == 0.0
    assert found["full"]["brier"] == pytest.approx(8 / 9)
    drop_bad = found["drop"]["bad"]
    # Bỏ bad thì chỉ còn good: đúng hết (độ chính xác cân bằng 1, Brier 0).
    assert drop_bad["balanced_accuracy"]["value"] == pytest.approx(-1.0)
    assert drop_bad["balanced_accuracy"]["ci"] == pytest.approx([-1.0, -1.0])
    assert drop_bad["brier"]["value"] == pytest.approx(-8 / 9)
    # Mọi ngày như nhau nên khoảng tin cậy trùng giá trị, kể cả dấu.
    assert drop_bad["brier"]["ci"] == pytest.approx([-8 / 9, -8 / 9])
    assert drop_bad["hit_rate"]["value"] == pytest.approx(-1.0)
    assert found["negative"] == ["bad"]
    assert found["clearly_negative"] == ["bad"]
    # `good` bị lấn át: bỏ đi thì chỉ còn `bad`, cũng sai hết, nên Δ bằng 0 và không âm.
    assert found["drop"]["good"]["balanced_accuracy"]["value"] == pytest.approx(0.0)
    assert found["drop"]["good"]["brier"]["value"] == pytest.approx(2 - 8 / 9)
    assert drop_bad["balanced_accuracy"]["p"] == 1.0


def test_a_negative_delta_whose_interval_crosses_zero_is_not_clearly_negative() -> None:
    forecasts, signals, weights = example(bad_weight=2.0, good_weight=1.0)
    # Đảo cả hai phương pháp ở ba ngày đầu: `bad` đúng 3/8 ngày, `good` đúng 5/8 ngày.
    flipped = signals["as_of_date"].isin(days(3))
    signals.loc[flipped, "direction"] *= -1

    found = contributions(
        forecasts,
        signals,
        aggregator=aggregator(),
        weights=weights,
        settings=AGGREGATOR,
        horizon_sessions={"h5": 1},
        bootstrap=BootstrapConfig(samples=199, block_multiple=1, confidence=0.9),
        significance=SIGNIFICANCE,
        seed=7,
    )["horizons"]["h5"]

    # Đủ bộ theo `bad`: (2/4 + 1/4) / 2; bỏ `bad` còn `good`: (2/4 + 3/4) / 2.
    accuracy = found["drop"]["bad"]["balanced_accuracy"]
    assert accuracy["value"] == pytest.approx(0.375 - 0.625)
    assert accuracy["ci"][0] < 0 < accuracy["ci"][1]
    assert found["negative"] == ["bad"]
    assert found["clearly_negative"] == []


def test_a_useful_method_has_a_positive_delta_a_small_p_and_is_not_negative() -> None:
    # good nặng gấp đôi → dự báo đúng cả 8 ngày; điểm: (2/3, 0, 1/3) → Brier (1/3)² + (1/3)² = 2/9.
    found_all = measure(*example(bad_weight=1.0, good_weight=2.0))
    found = found_all["horizons"]["h5"]

    assert found["full"]["balanced_accuracy"] == 1.0
    assert found["full"]["brier"] == pytest.approx(2 / 9)
    drop_good = found["drop"]["good"]
    # Bỏ good thì chỉ còn bad: sai hết.
    assert drop_good["balanced_accuracy"]["value"] == pytest.approx(1.0)
    assert drop_good["balanced_accuracy"]["ci"] == pytest.approx([1.0, 1.0])
    assert drop_good["brier"]["value"] == pytest.approx(2 - 2 / 9)
    assert drop_good["hit_rate"]["value"] == pytest.approx(1.0)
    # Mọi mẫu bootstrap đều có Δ > 0: p = (1 + 0) / (199 + 1).
    assert drop_good["balanced_accuracy"]["p"] == pytest.approx(1 / 200)
    # Bốn kiểm định (solo và bỏ-từng-cái của hai phương pháp); Holm nhân p nhỏ nhất với 4.
    assert found_all["m"] == 4
    assert drop_good["balanced_accuracy"]["p_adj"] == pytest.approx(4 / 200)
    assert drop_good["significant"] is True
    assert found_all["alpha"] == 0.05
    assert "good" not in found["negative"]
    assert found["clearly_negative"] == []


def test_every_variant_uses_the_same_day_weights() -> None:
    forecasts, signals, weights = example(bad_weight=1.0, good_weight=2.0)

    first = measure(forecasts, signals, weights)
    second = measure(forecasts, signals, weights)

    assert first == second


def test_solo_reports_the_method_alone_with_a_permutation_p() -> None:
    found = measure(*example(bad_weight=1.0, good_weight=2.0))["horizons"]["h5"]["solo"]

    assert found["good"]["balanced_accuracy"] == 1.0
    assert found["bad"]["balanced_accuracy"] == 0.0
    # 8 ngày nằm gọn trong một khối nên hoán vị không đổi gì: p = 1.
    assert found["good"]["p"] == 1.0
    assert found["good"]["significant"] is False
    assert found["good"]["n_effective"] > 0


# --- Tương quan, xếp hạng, phương pháp lỗi ------------------------------------------------


def test_signal_correlation_matches_numpy_corrcoef() -> None:
    rng = np.random.default_rng(3)
    rows = []
    scores = {"a": rng.normal(size=40), "b": rng.normal(size=40)}
    scores["c"] = 0.7 * scores["a"] + 0.3 * rng.normal(size=40)
    for name, values in scores.items():
        for day, value in zip(days(40), values, strict=True):
            # Điểm có dấu = hướng × độ mạnh × độ tin cậy; hướng ±1, độ tin cậy 1.
            rows.append(
                {
                    "symbol": "AAA",
                    "horizon": "h5",
                    "as_of_date": day,
                    "analyzer_id": name,
                    "direction": 1 if value >= 0 else -1,
                    "strength": min(abs(value) / 4, 1.0),
                    "confidence": 1.0,
                    "p_up": math.nan,
                    "p_side": math.nan,
                    "p_down": math.nan,
                    "tags": "",
                    "fwd_return": 0.0,
                }
            )
    signals = pd.DataFrame(rows, columns=list(SIGNAL_COLUMNS))

    found = signal_correlation(signals)["h5"]

    signed = {
        name: np.where(values >= 0, 1.0, -1.0) * np.minimum(np.abs(values) / 4, 1.0)
        for name, values in scores.items()
    }
    expected = np.corrcoef([signed["a"], signed["b"], signed["c"]])
    assert found["ids"] == ["a", "b", "c"]
    assert np.array(found["matrix"]) == pytest.approx(expected)


def test_rank_orders_methods_by_their_own_balanced_accuracy() -> None:
    solo: dict[str, Mapping[str, float | None]] = {
        "x": {"balanced_accuracy": 0.41},
        "y": {"balanced_accuracy": 0.55},
        "z": {"balanced_accuracy": None},
        "w": {"balanced_accuracy": 0.55},
    }

    assert rank(solo) == ["w", "y", "x", "z"]


def test_a_failed_analyzer_is_left_out_with_its_reason_and_m_counts_real_tests() -> None:
    forecasts, signals, weights = example(bad_weight=1.0, good_weight=2.0)
    weights["broken"] = 1.0

    found = contributions(
        forecasts,
        signals,
        aggregator=aggregator(),
        weights=weights,
        settings=AGGREGATOR,
        horizon_sessions=SESSIONS,
        bootstrap=BOOTSTRAP,
        significance=SIGNIFICANCE,
        seed=7,
        skipped={"broken": "RuntimeError: lỗi giả"},
    )

    assert found["skipped"] == {"broken": "RuntimeError: lỗi giả"}
    assert set(found["horizons"]["h5"]["drop"]) == {"good", "bad"}
    # Hai phương pháp × (solo + bỏ từng cái) = 4; phương pháp lỗi không tạo kiểm định nào.
    assert found["m"] == 4
