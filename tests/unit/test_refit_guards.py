"""Chọn mẫu, mã trạng thái và từng rào chắn của tái học (FR-033, FR-034)."""

from typing import Any

import pandas as pd
import pytest

from stock_analysis.backtest.refit import RefitResult, known_until, select_samples
from stock_analysis.core.learned import Calibration, GuardResult, LearnedParams, LearnedState
from tests.helpers.learned import state
from tests.helpers.learning import SESSIONS, day, learn, learning, tables

SIGNALS, LABELS = tables()


def guard(result: RefitResult, name: str) -> GuardResult:
    return next(item for item in result.guards if item.name == name)


def parent(good: float, calibration: Calibration | None = None, **changes: Any) -> LearnedState:
    weights = {"coin": round(1 - good, 6), "good": good}
    params = {"h5": LearnedParams(weights=weights, calibration=calibration)}
    return state("parent", params=params, **changes)


def test_only_valid_samples_are_chosen() -> None:
    labels = LABELS.copy()
    labels.loc[0, "status"] = "suspect"
    labels.loc[1, "status"] = "unevaluable"
    labels.loc[2, "actual"] = None

    chosen = select_samples(labels, known_until=day(100), locked=[(day(50), day(60))])

    first = chosen[chosen["symbol"] == "AAA"]["as_of_date"].tolist()
    # Đáo hạn sau 5 phiên: từ ngày 45 đã chạm cửa sổ khóa; ngày 95 là mẫu cuối đã biết.
    assert first == [*SESSIONS[3:45], *SESSIONS[61:96]]


def test_labels_are_known_only_after_the_embargo() -> None:
    assert known_until(SESSIONS, SESSIONS[480], embargo=20) == SESSIONS[460]
    assert known_until(SESSIONS, SESSIONS[3], embargo=20) is None


def test_the_state_id_depends_only_on_the_content() -> None:
    first = learn(SIGNALS, LABELS)
    shuffled = learn(SIGNALS.sample(frac=1, random_state=1), LABELS.sample(frac=1, random_state=2))
    elsewhere = learn(SIGNALS, LABELS, run_id="other", code_version="other")

    assert first.state is not None
    assert first.outcome == "candidate"
    assert len(first.state.state_id) == 16
    for other in (shuffled, elsewhere):
        assert other.state is not None
        assert other.state.state_id == first.state.state_id
    changed = learn(SIGNALS, LABELS, learning=learning(shrinkage=0.2))
    assert changed.state is not None
    assert changed.state.state_id != first.state.state_id


def test_the_same_data_gives_no_new_candidate() -> None:
    first = learn(SIGNALS, LABELS).state
    assert first is not None

    child = learn(SIGNALS, LABELS, parent=first, cutoff=day(490))
    tried = learn(SIGNALS, LABELS, known_fingerprints=[first.data_fingerprint])
    newer = learn(SIGNALS, LABELS, parent=first, cutoff=day(490), known_until=day(485))

    assert (child.outcome, child.state) == ("no_new_labels", None)
    assert (tried.outcome, tried.state) == ("no_new_labels", None)
    assert newer.outcome != "no_new_labels"


def test_a_good_method_gains_weight_and_every_guard_passes() -> None:
    result = learn(SIGNALS, LABELS)

    assert result.state is not None
    found = result.state.params["h5"]
    assert found.weights["good"] > 0.6
    assert found.calibration is not None
    assert found.n_effective == pytest.approx(471 / 5)
    assert [item.name for item in result.guards] == [
        "effective_samples",
        "finite",
        "weight_bounds",
        "max_change",
        "noninferiority",
        "ece",
    ]
    assert {item.status for item in result.guards} == {"passed"}


def test_too_few_effective_samples_is_not_a_failure() -> None:
    old = parent(0.7)

    result = learn(SIGNALS, LABELS, parent=old, learning=learning(min_effective_samples=95))

    assert (result.outcome, result.state) == ("insufficient", None)
    assert guard(result, "effective_samples").status == "insufficient"


def test_one_short_horizon_keeps_its_old_parameters() -> None:
    signals, labels = tables(horizons={"h5": 5, "h20": 20})
    weights = {"coin": 0.5, "good": 0.5}
    old = state(
        "parent",
        params={"h5": LearnedParams(weights=weights), "h20": LearnedParams(weights=weights)},
    )

    result = learn(signals, labels, parent=old, horizons={"h5": 5, "h20": 20})

    assert result.outcome == "candidate"
    assert result.state is not None
    assert result.state.params["h20"] == old.params["h20"]
    assert result.state.params["h5"] != old.params["h5"]


def test_the_change_guard_and_the_bounds_guard_use_the_configured_limits() -> None:
    tight = learn(SIGNALS, LABELS, learning=learning(max_weight_delta=0.05))

    assert guard(tight, "max_change").status == "passed"
    assert guard(tight, "max_change").value == pytest.approx(0.05)
    assert guard(tight, "max_change").limit == 0.05
    assert guard(tight, "weight_bounds").status == "passed"


def test_guards_catch_weights_outside_the_limits(monkeypatch: pytest.MonkeyPatch) -> None:
    """Hàm học đã giữ giới hạn, nên phải ép nó sai để thấy rào chắn thật sự chặn."""
    from stock_analysis.backtest import refit as module
    from stock_analysis.backtest.learning import LearnedWeights

    def outside(*_: Any, **__: Any) -> LearnedWeights:
        return LearnedWeights({"coin": 0.01, "good": 0.99}, uniform=False, kept=())

    monkeypatch.setattr(module, "learn_weights", outside)
    result = learn(SIGNALS, LABELS, learning=learning(max_weight_delta=0.1))

    assert result.outcome == "rejected"
    assert result.state is not None
    assert guard(result, "weight_bounds").status == "failed"
    assert guard(result, "max_change").status == "failed"


def test_a_non_finite_result_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    from stock_analysis.backtest import refit as module

    def broken(points: Any, calibration: Any) -> Any:
        return points * float("nan") if calibration is not None else points

    monkeypatch.setattr(module, "calibrate_points", broken)
    result = learn(SIGNALS, LABELS)

    assert result.outcome == "rejected"
    assert guard(result, "finite").status == "failed"
    assert guard(result, "noninferiority").status == "failed"


def flipped_tail() -> pd.DataFrame:
    """Phương pháp tốt đột ngột sai hướng trong 60 ngày kiểm tra cuối (phiên 411 đến 470)."""
    signals = SIGNALS.copy()
    late = (signals["as_of_date"] >= day(411)) & (signals["analyzer_id"] == "good")
    signals.loc[late, "direction"] *= -1
    return signals


# Trạng thái cha gần như luôn cho ba điểm đều nhau: không giỏi nhưng khớp tần suất thật.
HUMBLE = Calibration(temperature=20)


def test_a_candidate_worse_on_the_last_sixty_days_is_rejected() -> None:
    old = parent(0.05, HUMBLE)

    worse = learn(flipped_tail(), LABELS, parent=old, learning=learning(max_weight_delta=0.9))

    assert worse.outcome == "rejected"
    found = guard(worse, "noninferiority")
    assert found.status == "failed"
    assert found.value is not None
    assert found.limit is not None
    assert found.value > found.limit
    loose = learning(max_weight_delta=0.9, noninferiority_margin=1.0)
    allowed = learn(flipped_tail(), LABELS, parent=old, learning=loose)
    assert guard(allowed, "noninferiority").status == "passed"


def test_a_higher_calibration_error_is_rejected() -> None:
    result = learn(flipped_tail(), LABELS, parent=parent(0.05, HUMBLE))

    found = guard(result, "ece")
    assert found.value is not None
    assert found.limit is not None
    assert (found.status == "failed") == (found.value > found.limit)
    assert found.status == "failed"


def test_the_trial_does_not_learn_from_the_comparison_window() -> None:
    """Đổi nhãn trong 60 ngày cuối đổi bản học lại, nhưng không đổi phần học thử."""
    labels = LABELS.copy()
    late = (labels["as_of_date"] >= day(411)) & (labels["as_of_date"] <= day(470))
    labels.loc[late, "actual"] = "UP"

    before, after = learn(SIGNALS, LABELS), learn(SIGNALS, labels)

    assert before.trial == after.trial
    assert before.state is not None
    assert after.state is not None
    assert before.state.params != after.state.params
