"""Chấm điểm dự báo đã đáo hạn: phép tính tay, trạng thái, cổ tức cổ phiếu, ngưỡng đã lưu.

Chuỗi giá nhỏ, nhãn theo ngưỡng cố định 1% và khung 2 phiên để tính tay được: giá tăng 2% mỗi
phiên ở 20 phiên đầu (vị trí 0–19), rồi đứng yên. Dự báo ở vị trí 30, đáo hạn ở vị trí 32.
"""

from dataclasses import replace
from datetime import UTC, date, datetime
from typing import Any

import numpy as np
import pandas as pd
import pytest

from stock_analysis.backtest import baselines as base_functions
from stock_analysis.backtest.forward import (
    Pending,
    ScoringSettings,
    SymbolEvidence,
    outcome_changed,
    price_revisions,
    score_forecast,
)
from stock_analysis.config.schema import LabelsConfig
from stock_analysis.core.models import (
    AdjustmentMismatch,
    CorporateAction,
    Forecast,
    Instrument,
    LabelRule,
    OutcomeBatch,
    Probs,
    QualityIssue,
    Reason,
    Signal,
)
from stock_analysis.indicators.engine import IndicatorEngine
from tests.helpers.backtest_world import calendar
from tests.helpers.indicators import load_builtin_plugins

load_builtin_plugins()

DAYS = calendar().trading_days(date(2020, 1, 2), date(2020, 6, 30))[:60]
T, TARGET = DAYS[30], DAYS[32]
LATEST = DAYS[-1]
NOW = datetime(2026, 12, 21, 10, tzinfo=UTC)
RUN = "6b0c0b0e-2d0f-4f2e-9c53-0a7a6f1d7c11"
LABELS = LabelsConfig(horizons={"h2": 2}, method="fixed", k=0.5, fixed_pct={"h2": 0.01})
SETTINGS = ScoringSettings(
    revision_tolerance=0.005,
    history_start=DAYS[0],
    labels=LABELS,
    min_train_sessions=5,
    refit_every=1,
    anchor=DAYS[0],
    embargo=0,
    random_draws=100,
    seed=7,
)


def table(closes: list[float]) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "symbol": "AAA",
            "date": pd.to_datetime(DAYS[: len(closes)]),
            "open": closes,
            "high": closes,
            "low": closes,
            "close": closes,
            "volume": 1_000,
            "derived": False,
        }
    )


def stepped() -> list[float]:
    """Tăng 2% mỗi phiên đến vị trí 19, rồi đứng yên."""
    rising = [100.0 * 1.02**i for i in range(20)]
    return rising + [rising[-1]] * 40


def forecast(**changes: Any) -> Forecast:
    values: dict[str, Any] = {
        "symbol": "AAA",
        "as_of_date": T,
        "horizon": "h2",
        "p_up": 0.5,
        "p_side": 0.3,
        "p_down": 0.2,
        "label": "UP",
        "uncertain": False,
        "confidence": 0.4,
        "agreement": 1.0,
        "aggregator_id": "weighted_vote",
        "label_rule": LabelRule(method="fixed", horizon_sessions=2, thr=0.01),
        "ref_close": stepped()[30],
        "data_cutoff": T,
        "forecast_id": "f-1",
        "signals_ref": ("s-1", "s-2", "s-3"),
        **changes,
    }
    return Forecast.model_validate(values)


def signals() -> list[Signal]:
    why = (Reason(code="TEST", text="lý do"),)
    common: dict[str, Any] = {
        "symbol": "AAA",
        "as_of_date": T,
        "analyzer_version": "1",
        "horizon": "h2",
    }
    return [
        Signal(
            **common,
            analyzer_id="trend",
            direction=1,
            strength=0.8,
            confidence=0.5,
            rationale=why,
            signal_id="s-1",
        ),
        Signal(
            **common, analyzer_id="momentum", direction=0, strength=0, confidence=0, signal_id="s-2"
        ),
        Signal(
            **common,
            analyzer_id="volatility_breakout",
            direction=-1,
            strength=0.6,
            confidence=0.5,
            probs=Probs(up=0.2, side=0.3, down=0.5),
            rationale=why,
            signal_id="s-3",
        ),
    ]


def evidence(closes: list[float] | None = None, **changes: Any) -> SymbolEvidence:
    values: dict[str, Any] = {
        "instrument": Instrument(symbol="AAA", exchange="HOSE", sector="bank"),
        "bars": table(closes or stepped()),
        "actions": (),
        "issues": (),
        "mismatches": (),
        **changes,
    }
    return SymbolEvidence(**values)


def score(
    *,
    found: Forecast | None = None,
    data: SymbolEvidence | None = None,
    settings: ScoringSettings = SETTINGS,
    data_day: date = LATEST,
) -> OutcomeBatch | Pending:
    return score_forecast(
        found or forecast(),
        signals(),
        data or evidence(),
        settings=settings,
        calendar=calendar(),
        indicators=IndicatorEngine(),
        data_day=data_day,
        run_id=RUN,
        code_version="abc123",
        code_dirty=False,
        evaluated_at=NOW,
    )


def batch(**arguments: Any) -> OutcomeBatch:
    found = score(**arguments)
    assert isinstance(found, OutcomeBatch), found
    return found


# --- T031: phép tính tay ---


def test_the_target_is_the_nth_session_after_the_forecast_day() -> None:
    outcome = batch().outcome

    assert (DAYS[30], DAYS[32]) == (T, TARGET)
    assert outcome.target_date == TARGET
    assert outcome.forecast_id == "f-1"
    assert outcome.status == "ok"


def test_the_return_is_the_adjusted_close_ratio_and_the_label_follows_the_threshold() -> None:
    outcome = batch().outcome

    assert outcome.period_return == pytest.approx(0.0)
    assert outcome.thr == 0.01
    assert outcome.actual == "SIDEWAYS"


def test_the_forecast_result_matches_the_hand_calculation() -> None:
    outcome = batch().outcome

    # Dự báo `UP`, thực tế `SIDEWAYS`.
    assert outcome.hit is False
    assert outcome.directional_hit is False
    # (0,5 − 0)² + (0,3 − 1)² + (0,2 − 0)² = 0,78
    assert outcome.brier == pytest.approx(0.78)


def test_a_rising_target_is_labelled_up_and_a_sideways_forecast_has_no_direction() -> None:
    closes = stepped()
    closes[31:] = [closes[30] * 1.05] * len(closes[31:])
    found = forecast(label="SIDEWAYS", ref_close=closes[30])

    outcome = batch(found=found, data=evidence(closes)).outcome

    assert outcome.period_return == pytest.approx(0.05)
    assert outcome.actual == "UP"
    assert outcome.hit is False
    assert outcome.directional_hit is None


def test_the_five_baselines_are_scored_on_live_data() -> None:
    rows = {row.baseline: row for row in batch().baselines}

    assert set(rows) == {"random", "majority", "persistence", "buy_hold", "climatology"}
    # Nhãn học (vị trí 0–28): 19 `UP`, 10 `SIDEWAYS`, 0 `DOWN`. Thực tế là `SIDEWAYS`.
    majority, buy_hold, persistence = rows["majority"], rows["buy_hold"], rows["persistence"]
    assert (majority.predicted_label, majority.hit, majority.directional_hit) == ("UP", 0.0, 0.0)
    assert (majority.p_up, majority.p_side, majority.p_down, majority.brier) == (1, 0, 0, 2.0)
    assert (buy_hold.predicted_label, buy_hold.hit, buy_hold.brier) == ("UP", 0.0, 2.0)
    # Nhãn đã biết gần nhất tại vị trí 30 là của vị trí 28: `SIDEWAYS`.
    assert (persistence.predicted_label, persistence.hit) == ("SIDEWAYS", 1.0)
    assert (persistence.directional_hit, persistence.brier) == (None, 0.0)

    climatology = rows["climatology"]
    assert climatology.predicted_label == "UP"
    assert (climatology.p_up, climatology.p_side, climatology.p_down) == pytest.approx(
        (19 / 29, 10 / 29, 0)
    )
    assert climatology.hit == 0.0
    # (19/29)² + (1 − 10/29)² = 722/841
    assert climatology.brier == pytest.approx(722 / 841)


def test_the_random_baseline_records_class_shares_and_the_expected_hit() -> None:
    row = {row.baseline: row for row in batch().baselines}["random"]
    shares = base_functions.random_shares(
        np.array([19, 10, 0]), draws=100, seed=7, key=f"AAA|h2|{T}"
    )

    assert row.predicted_label is None
    assert (row.p_up, row.p_side, row.p_down) == pytest.approx(tuple(shares))
    assert row.hit == pytest.approx(shares[1])
    assert row.p_up + row.p_side + row.p_down == pytest.approx(1.0)


# --- T032: kết quả từng phương pháp ---


def test_each_signal_is_scored_by_its_direction_and_its_probabilities() -> None:
    rows = {row.signal_id: row for row in batch().signals}

    trend = rows["s-1"]
    # strength 0,8 × confidence 0,5 → điểm lớp chọn 1/3 + 2/3 × 0,4 = 0,6; hai lớp kia 0,2.
    assert (trend.analyzer_id, trend.direction, trend.hit) == ("trend", 1, False)
    assert trend.directional_hit is False
    assert trend.brier == pytest.approx(0.36 + 0.64 + 0.04)
    assert trend.informative is True

    breakout = rows["s-3"]
    assert (breakout.hit, breakout.directional_hit) == (False, False)
    assert breakout.brier == pytest.approx(0.04 + 0.49 + 0.25)


def test_an_empty_signal_is_still_recorded_and_marked_not_informative() -> None:
    rows = {row.signal_id: row for row in batch().signals}

    empty = rows["s-2"]
    assert (empty.direction, empty.informative) == (0, False)
    # Hướng 0 là đi ngang, trùng nhãn thực; không có hướng nên không có `directional_hit`.
    assert (empty.hit, empty.directional_hit) == (True, None)
    assert empty.brier == pytest.approx(6 / 9)
    assert len(rows) == 3


# --- T033: cổ tức cổ phiếu ---


def test_a_stock_dividend_in_the_window_does_not_make_a_false_down_label() -> None:
    closes = [100.0] * 31 + [80.0] * 29
    event = CorporateAction(
        symbol="AAA",
        ex_date=DAYS[31],
        type="stock_dividend",
        ratio=0.25,
        source="manual",
    )
    found = forecast(ref_close=100.0)

    outcome = batch(found=found, data=evidence(closes, actions=(event,))).outcome

    assert outcome.status == "ok"
    assert outcome.period_return == pytest.approx(0.0)
    assert outcome.actual == "SIDEWAYS"
    snapshot = outcome.data_snapshot
    assert (snapshot["raw_close_t"], snapshot["raw_close_target"]) == (100.0, 80.0)
    assert snapshot["adj_close_target"] == pytest.approx(snapshot["adj_close_t"])
    assert [item["type"] for item in snapshot["events"]] == ["stock_dividend"]


# --- US6: nguồn sửa giá trong khoảng chờ ---

REVISED_AT = datetime(2020, 8, 1, tzinfo=UTC)


def history(day: date, *, factor: float = 1.02, reason: str = "source_revision") -> pd.DataFrame:
    """Lịch sử giá: ngày `day` từng có giá bằng giá hiện tại nhân `factor`."""
    close = dict(zip(DAYS, stepped(), strict=True))[day]
    return pd.DataFrame(
        {
            "date": [day.isoformat()],
            "close": [close * factor],
            "replaced_at": [REVISED_AT.isoformat()],
            "reason": [reason],
        }
    )


def revised_status(table_of_changes: pd.DataFrame, **changes: Any) -> str:
    found = price_revisions(table_of_changes, table(stepped()), tolerance=0.005)
    data = evidence(revisions=tuple(found))
    made = forecast(created_at=datetime(2020, 3, 1, tzinfo=UTC), **changes)
    return batch(found=made, data=data).outcome.status


@pytest.mark.parametrize("position", [30, 31, 32])
def test_a_revised_price_inside_the_waiting_period_makes_the_outcome_suspect(
    position: int,
) -> None:
    assert revised_status(history(DAYS[position])) == "suspect"


@pytest.mark.parametrize("position", [29, 33])
def test_a_revised_price_outside_the_waiting_period_does_not_matter(position: int) -> None:
    assert revised_status(history(DAYS[position])) == "ok"


def test_small_or_derived_changes_are_not_revisions() -> None:
    assert revised_status(history(DAYS[31], factor=1.004)) == "ok"
    for reason in ("derived_replaced", "derived_recomputed", "source_switch"):
        assert revised_status(history(DAYS[31], reason=reason)) == "ok"


def test_a_revision_known_before_the_forecast_does_not_matter() -> None:
    late = datetime(2020, 9, 1, tzinfo=UTC)
    found = price_revisions(history(DAYS[31]), table(stepped()), tolerance=0.005)

    outcome = batch(found=forecast(created_at=late), data=evidence(revisions=tuple(found))).outcome

    assert outcome.status == "ok"
    assert [(item.day, item.replaced_at) for item in found] == [(DAYS[31], REVISED_AT)]


# --- T034: ngưỡng đã lưu ---


def test_the_stored_threshold_wins_and_baselines_follow_the_stored_label_settings() -> None:
    closes = [100.0 * 1.015**i for i in range(60)]
    found = forecast(ref_close=closes[30])
    strict = replace(SETTINGS, labels=LABELS.model_copy(update={"fixed_pct": {"h2": 0.05}}))

    first = batch(found=found, data=evidence(closes))
    second = batch(found=found, data=evidence(closes), settings=strict)

    # Lợi suất 2 phiên là 3,02%: vượt ngưỡng đã lưu 1% (UP) dù cấu hình mới đòi 5%.
    for result in (first, second):
        assert result.outcome.thr == 0.01
        assert result.outcome.actual == "UP"
    majority = {r.baseline: r for r in first.baselines}["majority"].predicted_label
    stricter = {r.baseline: r for r in second.baselines}["majority"].predicted_label
    assert (majority, stricter) == ("UP", "SIDEWAYS")


# --- T035: không chấm được và chưa đáo hạn ---


def test_a_suspended_symbol_is_unevaluable() -> None:
    suspended = Instrument(symbol="AAA", exchange="HOSE", sector="bank", suspended_from=DAYS[31])

    result = batch(data=evidence(instrument=suspended))

    assert result.outcome.status == "unevaluable"
    assert "tạm ngừng" in (result.outcome.reason or "")
    assert (result.signals, result.baselines) == ((), ())
    assert result.outcome.actual is None


def test_a_missing_target_day_with_later_prices_is_unevaluable() -> None:
    bars = table(stepped())
    bars = bars[bars["date"] != pd.Timestamp(TARGET)]

    result = batch(data=evidence(bars=bars))

    assert result.outcome.status == "unevaluable"
    assert "thiếu giá" in (result.outcome.reason or "")
    assert result.outcome.target_date == TARGET


def test_a_forecast_without_a_threshold_is_unevaluable() -> None:
    found = forecast(label_rule=LabelRule(method="fixed", horizon_sessions=2, thr=None))

    result = batch(found=found)

    assert result.outcome.status == "unevaluable"
    assert "ngưỡng" in (result.outcome.reason or "")


def test_too_few_training_labels_for_the_baselines_is_unevaluable() -> None:
    result = batch(settings=replace(SETTINGS, min_train_sessions=1_000))

    assert result.outcome.status == "unevaluable"
    assert "nhãn học" in (result.outcome.reason or "")
    assert result.baselines == ()


def test_a_symbol_with_no_price_from_the_target_day_waits_for_data() -> None:
    bars = table(stepped())
    bars = bars[bars["date"] < pd.Timestamp(TARGET)]

    found = score(data=evidence(bars=bars))

    assert isinstance(found, Pending)
    assert found.forecast_id == "f-1"
    assert found.target_date == TARGET
    assert "chưa có giá" in found.reason


def test_a_forecast_not_yet_mature_is_pending() -> None:
    found = score(data_day=DAYS[31])

    assert isinstance(found, Pending)
    assert "chưa đáo hạn" in found.reason


# --- T036: nghi vấn ---


def test_a_revised_close_on_the_forecast_day_is_suspect() -> None:
    closes = stepped()
    closes[30] *= 1.01  # lệch 1% so với `ref_close`, quá mức 0,5%
    found = forecast(ref_close=stepped()[30])

    result = batch(found=found, data=evidence(closes)).outcome

    assert result.status == "suspect"
    assert "ref_close" in (result.reason or "")
    assert result.actual is not None


def test_a_small_revision_within_the_tolerance_is_fine() -> None:
    closes = stepped()
    closes[30] *= 1.004
    found = forecast(ref_close=stepped()[30])

    assert batch(found=found, data=evidence(closes)).outcome.status == "ok"


def issue(day: date, rule: str = "Q_PRICE_JUMP") -> QualityIssue:
    return QualityIssue.model_validate(
        {"symbol": "AAA", "date": day, "rule": rule, "severity": "WARN", "message": "nhảy giá"}
    )


def test_a_price_jump_inside_the_window_is_suspect() -> None:
    result = batch(data=evidence(issues=(issue(DAYS[31]),))).outcome

    assert result.status == "suspect"
    assert "Q_PRICE_JUMP" in (result.reason or "")


@pytest.mark.parametrize("day", [T, DAYS[33], DAYS[10]])
def test_a_price_jump_outside_the_window_is_ignored(day: date) -> None:
    assert batch(data=evidence(issues=(issue(day),))).outcome.status == "ok"


def test_other_quality_rules_are_ignored() -> None:
    assert batch(data=evidence(issues=(issue(DAYS[31], "Q_ZERO_VOLUME"),))).outcome.status == "ok"


def mismatch(kind: str, day: date) -> AdjustmentMismatch:
    return AdjustmentMismatch.model_validate(
        {"symbol": "AAA", "change_date": day, "kind": kind, "affected_sessions": 3}
    )


def test_a_price_mismatch_inside_the_window_is_suspect() -> None:
    result = batch(data=evidence(mismatches=(mismatch("price_mismatch", DAYS[32]),))).outcome

    assert result.status == "suspect"
    assert "price_mismatch" in (result.reason or "")


def test_an_inferred_event_is_not_suspect() -> None:
    data = evidence(mismatches=(mismatch("inferred", DAYS[31]),))

    assert batch(data=data).outcome.status == "ok"


def test_a_suspect_outcome_keeps_its_numbers_but_has_no_effect_on_the_baselines() -> None:
    result = batch(data=evidence(issues=(issue(DAYS[31]),)))

    assert result.outcome.status == "suspect"
    assert result.outcome.hit is False
    assert len(result.baselines) == 5
    assert len(result.signals) == 3


# --- T037: so sánh hai lần chấm ---


def test_outcome_changed_ignores_identical_results() -> None:
    old, new = batch().outcome, batch().outcome

    assert outcome_changed(old, new) is False


def test_outcome_changed_sees_a_new_data_fingerprint() -> None:
    old = batch().outcome
    snapshot = {**old.data_snapshot, "data_fingerprint": "different"}

    assert outcome_changed(old, old.model_copy(update={"data_snapshot": snapshot})) is True


def test_outcome_changed_sees_a_new_label_or_status() -> None:
    old = batch().outcome

    assert outcome_changed(old, old.model_copy(update={"actual": "UP"})) is True
    assert outcome_changed(old, old.model_copy(update={"status": "suspect"})) is True


def test_outcome_changed_ignores_the_run_and_the_time() -> None:
    old = batch().outcome
    later = old.model_copy(
        update={
            "run_id": "11111111-2d0f-4f2e-9c53-0a7a6f1d7c11",
            "evaluated_at": datetime(2027, 1, 1, tzinfo=UTC),
        }
    )

    assert outcome_changed(old, later) is False


def test_the_fingerprint_changes_when_a_price_in_the_window_changes() -> None:
    closes = stepped()
    first = batch().outcome.data_snapshot["data_fingerprint"]
    closes[31] += 0.5

    second = batch(data=evidence(closes)).outcome.data_snapshot["data_fingerprint"]

    assert first != second
