"""`quant`: chọn chế độ, biến động, VNINDEX và cô lập lỗi."""

from typing import Any

import pytest

from stock_analysis.analyzers import quant
from stock_analysis.config.schema import QuantParams
from stock_analysis.core.analyzer import run_analyzers
from stock_analysis.core.context import AnalysisContext
from stock_analysis.indicators.engine import IndicatorEngine
from tests.helpers.analysis import HORIZONS, context_at, price_table
from tests.helpers.bars import rising
from tests.helpers.indicators import load_builtin_plugins

load_builtin_plugins()
PARAMS = QuantParams()


@pytest.mark.parametrize(
    ("hurst", "slope", "z", "stationary", "expected"),
    [
        (0.6, 2.0, 0.0, False, (1, 0.8, "QUANT_TREND_UP")),
        (0.6, -2.0, 0.0, False, (-1, 0.8, "QUANT_TREND_DOWN")),
        (0.4, 2.0, -2.0, True, (1, 0.5, "QUANT_REVERT_UP")),
        (0.4, 2.0, 3.0, True, (-1, 0.75, "QUANT_REVERT_DOWN")),
        (0.4, 2.0, -3.0, False, (0, 0.0, "QUANT_NO_REGIME")),
        (0.4, 2.0, -1.9, True, (0, 0.0, "QUANT_NO_REGIME")),
        (0.5, 2.0, -3.0, True, (0, 0.0, "QUANT_NO_REGIME")),
        (float("nan"), 2.0, -3.0, True, (0, 0.0, "QUANT_NO_REGIME")),
    ],
)
def test_regimes(
    hurst: float, slope: float, z: float, stationary: bool, expected: tuple[int, float, str]
) -> None:
    found = quant.judge_regime(
        hurst=hurst, slope=slope, r2=0.8, z=z, stationary=stationary, params=PARAMS
    )

    assert found == expected


def test_a_missing_benchmark_is_recorded_not_an_error() -> None:
    bars = price_table(rising(300))
    context = AnalysisContext.from_raw(
        symbol="MBB",
        as_of=bars["date"].iloc[-1].date(),
        horizons=HORIZONS,
        bars=bars,
        actions=(),
        index_bars=bars.iloc[:0],
        indicators=IndicatorEngine(),
    )

    signals = quant.QuantAnalyzer(PARAMS).analyze(context)

    assert signals[0].metadata["benchmark_missing"] is True


def test_high_volatility_only_lowers_confidence() -> None:
    bars = price_table(rising(300))
    wild = bars.copy()
    for step, row in enumerate(wild.index[-5:]):
        wild.loc[row, ["open", "high", "low", "close"]] *= 1.15 if step % 2 else 0.87
    analyzer = quant.QuantAnalyzer(PARAMS)

    calm = analyzer.analyze(context_at(bars))[0]
    loud = analyzer.analyze(context_at(wild))[0]

    assert loud.metadata["vol_high"]
    assert not calm.metadata["vol_high"]
    assert loud.confidence in (0.0, pytest.approx(0.35))


def test_volatility_and_benchmark_never_change_the_direction(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(quant, "judge_regime", lambda **_: (1, 0.8, "QUANT_TREND_UP"))
    bars = price_table(rising(300))
    wild = bars.copy()
    for step, row in enumerate(wild.index[-5:]):
        wild.loc[row, ["open", "high", "low", "close"]] *= 1.15 if step % 2 else 0.87
    analyzer = quant.QuantAnalyzer(PARAMS)

    calm = analyzer.analyze(context_at(bars))[0]
    loud = analyzer.analyze(context_at(wild))[0]

    assert (calm.direction, calm.strength, calm.confidence) == (1, 0.8, 0.5)
    assert (loud.direction, loud.strength) == (1, 0.8)
    assert loud.confidence == pytest.approx(0.35)
    # So với chính nó thì sức mạnh tương đối bằng 0; chỉ nằm trong `metadata`.
    assert calm.metadata["rs"] == pytest.approx(0.0)


@pytest.mark.parametrize(
    "code", ["QUANT_TREND_UP", "QUANT_TREND_DOWN", "QUANT_REVERT_UP", "QUANT_REVERT_DOWN"]
)
def test_a_reason_reads_as_a_sentence_not_as_its_code(
    code: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    direction = quant.QuantAnalyzer.REASON_CODES[code]
    monkeypatch.setattr(quant, "judge_regime", lambda **_: (direction, 0.8, code))

    signal = quant.QuantAnalyzer(PARAMS).analyze(context_at(price_table(rising(300))))[0]

    assert signal.rationale
    for reason in signal.rationale:
        assert reason.text
        assert reason.code not in reason.text


def test_an_error_is_isolated(monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(*args: object) -> None:
        raise RuntimeError("hỏng")

    monkeypatch.setattr(quant, "adf_statistic", broken)
    bars = price_table(rising(300))

    analyzer: Any = quant.QuantAnalyzer(PARAMS)

    outcome = run_analyzers((analyzer,), context_at(bars))

    assert "quant" in outcome.errors
