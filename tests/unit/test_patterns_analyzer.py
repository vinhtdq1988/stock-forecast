"""`patterns`: ngữ cảnh xu hướng, `metadata["events"]`, hằng số và cô lập lỗi."""

from typing import Any

import pandas as pd
import pytest

from stock_analysis.analyzers import patterns
from stock_analysis.config.schema import PatternsParams
from stock_analysis.core.analyzer import run_analyzers
from stock_analysis.core.models import Signal
from tests.helpers.analysis import context_at, price_table
from tests.helpers.bars import falling, rising
from tests.helpers.indicators import load_builtin_plugins

load_builtin_plugins()
PARAMS = PatternsParams()


def with_hammer(bars: pd.DataFrame) -> pd.DataFrame:
    """Thay nến cuối bằng một nến búa quanh giá đóng cửa trước đó."""
    bars = bars.copy()
    # 12 phiên cuối đổi 1% mỗi phiên theo chiều sẵn có, để ngữ cảnh vượt ngưỡng 3%.
    step = 0.99 if bars["close"].iloc[-1] < bars["close"].iloc[0] else 1.01
    for offset, row in enumerate(bars.index[-13:-1], start=1):
        bars.loc[row, ["open", "high", "low", "close"]] *= step**offset
    base = float(bars["close"].iloc[-2])
    last = bars.index[-1]
    hammer = [base * factor for factor in (1.0, 1.011, 0.95, 1.01)]
    bars.loc[last, ["open", "high", "low", "close"]] = hammer
    return bars


def analyze(bars: pd.DataFrame) -> Signal:
    return patterns.PatternsAnalyzer(PARAMS).analyze(context_at(bars))[0]


def test_a_hammer_counts_after_a_downtrend_only() -> None:
    down = analyze(with_hammer(price_table(falling(200))))
    up = analyze(with_hammer(price_table(rising(200))))

    assert "CANDLE_HAMMER" in down.metadata["events"]
    assert (down.direction, down.strength, down.confidence) == (1, 0.6, 0.5)
    assert "CANDLE_HAMMER" in {reason.code for reason in down.rationale}
    # Vẫn ghi sự kiện dù không hợp ngữ cảnh.
    assert "CANDLE_HAMMER" in up.metadata["events"]
    assert up.direction == 0
    assert up.is_empty


@pytest.mark.parametrize("code", sorted(patterns.PATTERN_DIRECTIONS))
def test_a_reason_reads_as_a_sentence_not_as_its_code(
    code: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    if not patterns.PATTERN_DIRECTIONS[code]:
        pytest.skip("Nến không có hướng thì không thành lý do")
    monkeypatch.setattr(patterns, "candle_patterns", lambda *args: [])
    monkeypatch.setattr(patterns, "price_patterns", lambda *args: [code])

    [reason] = analyze(price_table(rising(200))).rationale

    assert reason.text
    assert code not in reason.text


def test_the_context_is_measured_before_the_pattern() -> None:
    closes = price_table(falling(50))["close"].to_numpy("float64")

    assert patterns.context_trend(closes, bars=1, params=PARAMS) == -1
    assert patterns.context_trend(closes[:5], bars=1, params=PARAMS) == 0


def test_an_error_is_isolated(monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(*args: object) -> None:
        raise RuntimeError("hỏng")

    monkeypatch.setattr(patterns, "price_patterns", broken)
    bars = price_table(rising(200))

    analyzer: Any = patterns.PatternsAnalyzer(PARAMS)

    outcome = run_analyzers((analyzer,), context_at(bars))

    assert "patterns" in outcome.errors
