"""Ba loại kết luận và bước tiếp theo (`contracts/backtest-report.md`)."""

import pytest

from stock_analysis.backtest.verdict import judge, next_step, overall

GOOD = [0.01, 0.05]
BAD = [-0.05, -0.01]
UNSURE = [-0.01, 0.03]


@pytest.mark.parametrize(
    ("balanced", "directional", "expected"),
    [
        (GOOD, GOOD, "better"),
        (BAD, GOOD, "not_better"),
        (GOOD, BAD, "not_better"),
        (BAD, None, "not_better"),
        (GOOD, UNSURE, "inconclusive"),
        (UNSURE, GOOD, "inconclusive"),
        (UNSURE, UNSURE, "inconclusive"),
        (GOOD, None, "inconclusive"),
        ([0.0, 0.05], GOOD, "inconclusive"),
        (GOOD, [-0.05, 0.0], "inconclusive"),
        (None, GOOD, "inconclusive"),
    ],
)
def test_both_measures_decide_the_verdict(
    balanced: list[float] | None, directional: list[float] | None, expected: str
) -> None:
    assert judge(balanced, directional) == expected


@pytest.mark.parametrize(
    ("verdicts", "expected"),
    [
        (["better", "better"], "better"),
        (["better", "inconclusive"], "inconclusive"),
        (["better", "not_better"], "not_better"),
        (["inconclusive", "not_better"], "not_better"),
        ([], "inconclusive"),
    ],
)
def test_the_horizon_verdict_covers_every_baseline(verdicts: list[str], expected: str) -> None:
    assert overall(verdicts) == expected  # type: ignore[arg-type]  # kết luận là chuỗi trong test


@pytest.mark.parametrize(
    ("verdict", "step"),
    [
        ("better", "phase_2_full"),
        ("not_better", "revise_analyzers"),
        ("inconclusive", "collect_live_forecasts"),
    ],
)
def test_the_next_step_follows_the_h5_verdict(verdict: str, step: str) -> None:
    found = next_step({"h5": verdict, "h20": "not_better"}, missing_symbols=[], missing_windows=[])  # type: ignore[dict-item]  # kết luận là chuỗi trong test

    assert found == (step, None)


@pytest.mark.parametrize(
    ("missing_symbols", "missing_windows", "words"),
    [(["VNM"], [], "VNM"), ([], ["2017H2"], "2017H2"), (["VNM"], ["2017H2"], "2017H2")],
)
def test_an_incomplete_run_has_no_next_step_but_a_reason(
    missing_symbols: list[str], missing_windows: list[str], words: str
) -> None:
    step, reason = next_step(
        {"h5": "better"}, missing_symbols=missing_symbols, missing_windows=missing_windows
    )

    assert step is None
    assert reason is not None
    assert words in reason


def test_without_the_h5_horizon_there_is_no_next_step() -> None:
    step, reason = next_step({"h20": "better"}, missing_symbols=[], missing_windows=[])

    assert step is None
    assert reason is not None
    assert "h5" in reason
