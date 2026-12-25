"""`volume_wyckoff`: từng quy tắc trên số tính tay (`contracts/analysis-methods.md`)."""

from datetime import date
from typing import Any

import pandas as pd
import pytest

from stock_analysis.analyzers import volume_wyckoff as vw
from stock_analysis.analyzers.divergence import find_divergence
from stock_analysis.config.schema import VolumeWyckoffParams
from stock_analysis.core.analyzer import run_analyzers
from stock_analysis.core.context import AnalysisContext
from stock_analysis.indicators.engine import IndicatorEngine
from tests.helpers.analysis import HORIZONS, context_at, price_table
from tests.helpers.bars import rising
from tests.helpers.indicators import load_builtin_plugins

load_builtin_plugins()
PARAMS = VolumeWyckoffParams()


def test_a_breakout_with_a_volume_spike_points_the_same_way() -> None:
    vote, weak = vw.breakout_vote(close=111, upper=110, lower=90, ratio=2.0, params=PARAMS)

    assert vote == (1, 1.0, 0.75, "VW_BREAKOUT_VOLUME_UP")
    assert not weak
    down, _ = vw.breakout_vote(close=89, upper=110, lower=90, ratio=3.0, params=PARAMS)
    assert down is not None
    assert down[0] == -1


def test_a_breakout_without_volume_has_no_opinion_and_is_marked_weak() -> None:
    levels: dict[str, Any] = {"upper": 110.0, "lower": 90.0, "params": PARAMS}

    assert vw.breakout_vote(close=111, ratio=1.9, **levels) == (None, True)
    assert vw.breakout_vote(close=100, ratio=5, **levels) == (None, False)


@pytest.mark.parametrize(
    ("adx", "width", "obv", "ad", "direction"),
    [
        (15, 0.05, 10.0, 5.0, 1),
        (15, 0.05, -10.0, -5.0, -1),
        (15, 0.05, 10.0, -5.0, None),
        (25, 0.05, 10.0, 5.0, None),
        (15, 0.20, 10.0, 5.0, None),
    ],
)
def test_accumulation_needs_a_flat_price_and_both_flows(
    adx: float, width: float, obv: float, ad: float, direction: int | None
) -> None:
    vote = vw.flow_vote(adx=adx, width=width, obv_change=obv, ad_change=ad, params=PARAMS)

    assert (None if vote is None else vote[0]) == direction


def test_mfi_against_the_direction_only_lowers_confidence() -> None:
    votes: list[vw.Vote] = [(1, 1.0, 0.75, "VW_BREAKOUT_VOLUME_UP")]

    assert vw.combine_votes(votes, mfi=50, params=PARAMS) == (1, 1.0, 0.75, False)
    assert vw.combine_votes(votes, mfi=85, params=PARAMS) == (1, 1.0, 0.375, True)
    # Quá bán cùng hướng tăng thì không phạt.
    assert vw.combine_votes(votes, mfi=10, params=PARAMS) == (1, 1.0, 0.75, False)


def test_opposite_votes_cancel_and_a_weak_average_is_not_emitted() -> None:
    up: vw.Vote = (1, 0.5, 0.5, "VW_ACCUMULATION")
    down: vw.Vote = (-1, 0.5, 0.5, "VW_DIVERGENCE_BEAR")

    assert vw.combine_votes([up, down], mfi=50, params=PARAMS)[0] == 0
    assert vw.combine_votes([(1, 0.4, 0.5, "X")], mfi=50, params=PARAMS)[0] == 0


def test_divergence_is_read_from_the_volume_line() -> None:
    low = pd.Series([10, 9, 8, 5, 8, 9, 10, 9, 8, 4, 8, 9, 10], dtype=float).to_numpy()
    line = pd.Series([0, 0, 0, 1, 0, 0, 0, 0, 0, 3, 0, 0, 0], dtype=float).to_numpy()

    assert find_divergence(low + 1, low, line, swing_window=2, window=60) == 1


@pytest.mark.parametrize(("sign", "code"), [(1, "VW_DIVERGENCE_BULL"), (-1, "VW_DIVERGENCE_BEAR")])
def test_a_divergence_votes_in_its_own_direction(
    monkeypatch: pytest.MonkeyPatch, sign: int, code: str
) -> None:
    monkeypatch.setattr(vw, "find_divergence", lambda *args, **kwargs: sign)

    # Giá tăng đều, khối lượng không đột biến: không có phiếu nào khác.
    found = vw.VolumeWyckoffAnalyzer(PARAMS).analyze(context_at(price_table(rising(200))))

    assert found
    for item in found:
        assert item.direction == item.metadata["divergence"] == sign
        assert code in [reason.code for reason in item.rationale]


def _signals(bars: pd.DataFrame) -> list[tuple[int, dict[str, object]]]:
    analyzer = vw.VolumeWyckoffAnalyzer(PARAMS)
    found = analyzer.analyze(context_at(bars))
    return [(item.direction, item.metadata) for item in found]


def test_a_volume_spike_breakout_on_a_real_table() -> None:
    bars = price_table(rising(200))
    bars["volume"] = bars["volume"].astype("float64")
    last = bars.index[-1]
    for name in ("close", "high"):
        bars.loc[last, name] = bars["high"].iloc[:-1].max() * 1.05
    quiet = bars.copy()
    bars.loc[last, "volume"] = bars["volume"].iloc[:-1].mean() * 5

    assert [direction for direction, _ in _signals(bars)] == [1] * len(HORIZONS)
    assert all(metadata["weak_breakout"] for _, metadata in _signals(quiet))


def test_too_few_sessions_means_no_opinion() -> None:
    analyzer: Any = vw.VolumeWyckoffAnalyzer(PARAMS)

    outcome = run_analyzers((analyzer,), context_at(price_table(rising(100))))

    assert "volume_wyckoff" in outcome.skipped
    assert not outcome.signals


@pytest.mark.parametrize("code", sorted(vw.VolumeWyckoffAnalyzer.REASON_CODES))
def test_a_reason_reads_as_a_sentence_not_as_its_code(code: str) -> None:
    reason = vw.VolumeWyckoffAnalyzer(PARAMS)._reason(code, {"ratio": 2.0, "mfi": 50.0})

    assert reason.text
    assert code not in reason.text


def test_an_error_inside_is_isolated_from_other_analyzers(monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(*args: object, **kwargs: object) -> None:
        raise RuntimeError("hỏng")

    monkeypatch.setattr(vw, "combine_votes", broken)
    bars = price_table(rising(200))
    context = AnalysisContext.from_raw(
        symbol="MBB",
        as_of=date.fromisoformat(str(bars["date"].iloc[-1].date())),
        horizons=HORIZONS,
        bars=bars,
        actions=(),
        index_bars=bars,
        indicators=IndicatorEngine(),
    )

    analyzer: Any = vw.VolumeWyckoffAnalyzer(PARAMS)

    outcome = run_analyzers((analyzer,), context)

    assert "volume_wyckoff" in outcome.errors
