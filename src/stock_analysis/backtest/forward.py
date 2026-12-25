"""Chấm điểm dự báo thật đã đáo hạn (F7.09): hàm thuần, không đọc kho dữ liệu.

Dùng chung định nghĩa của backtest: `classify_return` cho nhãn thực, `symbol_label_codes` và
`day_baselines` cho năm baseline. Baseline sống chỉ dùng dữ liệu đến ngày dự báo *t*, nhãn học
theo bản chụp cấu hình lúc dự báo; ngưỡng nhãn lấy từ chính dự báo, không đọc lại cấu hình.

Ngày đích là phiên thứ `N` sau *t* theo lịch (`N = label_rule.horizon_sessions`). Lợi suất là
`adj_close[đích] / adj_close[t] − 1` trên chuỗi điều chỉnh bằng sự kiện đến ngày đích, nên cổ tức
cổ phiếu trong `(t, đích]` không thành nhãn “giảm” giả.
"""

import math
from collections.abc import Collection, MutableMapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any

import pandas as pd

from stock_analysis.aggregators.frame import signal_probs
from stock_analysis.backtest.baselines import BASELINES, DayBaselines, day_baselines
from stock_analysis.backtest.label_series import SymbolLabels, symbol_label_codes
from stock_analysis.backtest.training import (
    CLASSES,
    TrainingSchedule,
    class_counts,
    embargo_sessions,
    last_training_position,
    require_training,
)
from stock_analysis.config.schema import AppConfig, LabelsConfig
from stock_analysis.core.adjustment.series import adjust_series
from stock_analysis.core.calendar import TradingCalendar
from stock_analysis.core.context import IndicatorProvider
from stock_analysis.core.errors import StockAnalysisError
from stock_analysis.core.fingerprint import data_fingerprint
from stock_analysis.core.labels import classify_return
from stock_analysis.core.models import (
    AdjustmentMismatch,
    BaselineName,
    BaselineOutcome,
    CorporateAction,
    Forecast,
    ForecastLabel,
    ForecastOutcome,
    Instrument,
    OutcomeBatch,
    QualityIssue,
    Signal,
    SignalOutcome,
)

_LABEL_OF_DIRECTION: dict[int, ForecastLabel] = {1: "UP", 0: "SIDEWAYS", -1: "DOWN"}
_PRICES = ("open", "high", "low", "close", "volume")
_EVENT_FIELDS = ("type", "seq", "ratio", "amount", "price", "factor", "source")


@dataclass(frozen=True)
class ScoringSettings:
    """Tham số chấm điểm. `labels` lấy từ bản chụp cấu hình của dự báo, phần còn lại từ cấu hình
    hiện hành. `embargo` là số phiên đã quy đổi (không còn là `auto`)."""

    revision_tolerance: float
    history_start: date
    labels: LabelsConfig
    min_train_sessions: int
    refit_every: int
    anchor: date
    embargo: int
    random_draws: int
    seed: int


def scoring_settings(config: AppConfig, labels: LabelsConfig) -> ScoringSettings:
    """Tham số chấm điểm từ cấu hình hiện hành; `labels` là cấu hình nhãn lúc dự báo."""
    backtest = config.backtest
    return ScoringSettings(
        revision_tolerance=config.evaluation.revision_tolerance,
        history_start=config.analysis.history_start,
        labels=labels,
        min_train_sessions=backtest.min_train_sessions,
        refit_every=backtest.refit_every,
        anchor=backtest.test_windows.first,
        embargo=embargo_sessions(backtest.embargo, labels.horizons),
        random_draws=backtest.random_baseline_draws,
        seed=backtest.seed,
    )


@dataclass(frozen=True)
class PriceRevision:
    """Một lần nguồn sửa giá đóng cửa của phiên `day`, từ `old` thành giá hiện tại `new`."""

    day: date
    old: float
    new: float
    replaced_at: datetime


def price_revisions(
    history: pd.DataFrame, bars: pd.DataFrame, *, tolerance: float
) -> list[PriceRevision]:
    """Các lần nguồn sửa giá quá `tolerance`, từ lịch sử giá và giá hiện tại của một mã.

    Chỉ tính dòng `source_revision`; giá quy đổi được thay bằng giá thật, hay đổi sang nguồn khác,
    không phải là nguồn sửa dữ liệu (FR-036).
    """
    rows = history[history["reason"] == "source_revision"]
    if rows.empty:
        return []
    current = {
        day.date(): float(close) for day, close in zip(bars["date"], bars["close"], strict=True)
    }
    found = []
    for value, old, at in zip(rows["date"], rows["close"], rows["replaced_at"], strict=True):
        day = pd.Timestamp(value).date()
        new = current.get(day)
        if new is not None and abs(float(old) / new - 1) > tolerance:
            found.append(PriceRevision(day, float(old), new, pd.Timestamp(at).to_pydatetime()))
    return found


def revisions_during(
    forecast: Forecast, target: date, revisions: Sequence[PriceRevision]
) -> list[PriceRevision]:
    """Các lần sửa giá trong `[ngày dự báo, target]`, xảy ra sau khi dự báo được tạo."""
    made = forecast.created_at
    return [
        item
        for item in revisions
        if forecast.as_of_date <= item.day <= target and (made is None or item.replaced_at > made)
    ]


@dataclass(frozen=True)
class SymbolEvidence:
    """Dữ liệu của một mã: giá gốc, sự kiện, vấn đề chất lượng, chỗ lệch điều chỉnh và các lần
    nguồn sửa giá.

    `issues` là vấn đề ở lần `quality` gần nhất; `mismatches` là chỗ lệch ở lần `adjust` gần nhất.
    """

    instrument: Instrument
    bars: pd.DataFrame
    actions: Sequence[CorporateAction]
    issues: Sequence[QualityIssue]
    mismatches: Sequence[AdjustmentMismatch]
    revisions: Sequence[PriceRevision] = ()


@dataclass(frozen=True)
class Pending:
    """Dự báo chưa chấm được vì chưa đáo hạn hoặc chưa có giá. Không ghi gì vào kho."""

    forecast_id: str
    symbol: str
    horizon: str
    as_of: date
    target_date: date | None
    reason: str


def live_baselines(
    bars: pd.DataFrame,
    actions: Collection[CorporateAction],
    *,
    symbol: str,
    as_of: date,
    horizon: str,
    horizon_sessions: int,
    settings: ScoringSettings,
    calendar: TradingCalendar,
    indicators: IndicatorProvider,
    cache: MutableMapping[tuple[str, date, str], SymbolLabels] | None = None,
) -> DayBaselines:
    """Năm baseline của (mã, khung, `as_of`), chỉ từ giá và sự kiện đến `as_of`.

    Đi đúng đường của engine backtest. Thiếu nhãn học thì báo `StockAnalysisError`. `cache` giữ
    chuỗi nhãn theo (mã, ngày, cấu hình nhãn) để các khung của cùng một ngày dùng chung.
    """
    if horizon not in settings.labels.horizons:
        raise StockAnalysisError(
            f"Khung {horizon} không có trong cấu hình nhãn của dự báo", symbol=symbol, date=as_of
        )
    key = (symbol, as_of, settings.labels.model_dump_json())
    series = None if cache is None else cache.get(key)
    if series is None:
        known = (bars["date"] >= pd.Timestamp(settings.history_start)) & (
            bars["date"] <= pd.Timestamp(as_of)
        )
        series = symbol_label_codes(
            bars[known],
            [action for action in actions if action.ex_date <= as_of],
            symbol=symbol,
            cutoff=as_of,
            history_start=settings.history_start,
            labels=settings.labels,
            indicators=indicators,
            calendar=calendar,
        )
        if cache is not None:
            cache[key] = series
    sessions = series.sessions
    if not sessions or sessions[-1] != as_of:
        raise StockAnalysisError(
            f"{as_of} không phải phiên trong lịch sử đã nạp", symbol=symbol, date=as_of
        )
    schedule = TrainingSchedule(sessions, anchor=settings.anchor, refit_every=settings.refit_every)
    position = schedule.position(as_of)
    refit = schedule.refit_position(as_of)
    if refit < 0:
        raise StockAnalysisError(
            f"Mốc học lại của {as_of} nằm trước đầu lịch sử", symbol=symbol, date=as_of
        )
    codes = series.codes[horizon]
    counts = class_counts(
        codes,
        last_training_position(refit, horizon_sessions=horizon_sessions, embargo=settings.embargo),
    )
    require_training(
        counts,
        settings.min_train_sessions,
        symbol=symbol,
        refit_day=sessions[refit],
        horizon=horizon,
    )
    return day_baselines(
        counts,
        codes,
        position,
        horizon_sessions,
        draws=settings.random_draws,
        seed=settings.seed,
        key=f"{symbol}|{horizon}|{as_of}",
    )


def _brier(probs: Sequence[float], actual: ForecastLabel) -> float:
    """Brier đa lớp: tổng bình phương chênh lệch với vector 0/1 của nhãn thực."""
    return float(sum((p - (label == actual)) ** 2 for p, label in zip(probs, CLASSES, strict=True)))


def _signal_outcome(signal: Signal, actual: ForecastLabel) -> SignalOutcome:
    predicted = _LABEL_OF_DIRECTION[signal.direction]
    return SignalOutcome(
        signal_id=signal.signal_id or "",
        analyzer_id=signal.analyzer_id,
        direction=signal.direction,
        hit=predicted == actual,
        directional_hit=None if predicted == "SIDEWAYS" else predicted == actual,
        brier=_brier(signal_probs(signal), actual),
        informative=not signal.is_empty,
    )


def _label_baseline(
    name: BaselineName,
    label: ForecastLabel,
    probs: tuple[float, float, float],
    actual: ForecastLabel,
) -> BaselineOutcome:
    right = float(label == actual)
    return BaselineOutcome(
        baseline=name,
        predicted_label=label,
        p_up=probs[0],
        p_side=probs[1],
        p_down=probs[2],
        hit=right,
        directional_hit=None if label == "SIDEWAYS" else right,
        brier=_brier(probs, actual),
    )


def _one_hot(label: ForecastLabel) -> tuple[float, float, float]:
    return (float(label == "UP"), float(label == "SIDEWAYS"), float(label == "DOWN"))


def _baseline_outcomes(day: DayBaselines, actual: ForecastLabel) -> tuple[BaselineOutcome, ...]:
    """Baseline có nhãn ghi xác suất 0/1. `climatology` ghi tần suất lớp (mốc cho Brier), nhãn
    là lớp phổ biến nhất. `random` ghi phần từng lớp; `hit` là xác suất đoán trúng kỳ vọng."""
    up, side, down = day.random
    directed = up + down
    chosen = {"UP": up, "SIDEWAYS": side, "DOWN": down}[actual]
    random = BaselineOutcome(
        baseline="random",
        p_up=up,
        p_side=side,
        p_down=down,
        hit=chosen,
        directional_hit=None
        if directed <= 0
        else (chosen if actual != "SIDEWAYS" else 0.0) / directed,
        brier=_brier(day.random, actual),
    )
    labelled = day.labels()
    rows = {
        "random": random,
        "majority": _label_baseline(
            "majority", labelled["majority"], _one_hot(day.majority), actual
        ),
        "persistence": _label_baseline(
            "persistence", labelled["persistence"], _one_hot(day.persistence), actual
        ),
        "buy_hold": _label_baseline(
            "buy_hold", labelled["buy_hold"], _one_hot(day.buy_hold), actual
        ),
        "climatology": _label_baseline(
            "climatology", labelled["climatology"], day.climatology, actual
        ),
    }
    return tuple(rows[name] for name in BASELINES)


_NO_INDEX = pd.DataFrame({"date": pd.to_datetime([]), **{name: [] for name in _PRICES}})


def _fingerprint(evidence: SymbolEvidence, settings: ScoringSettings, until: date) -> str:
    return data_fingerprint(
        bars=evidence.bars,
        actions=evidence.actions,
        index_bars=_NO_INDEX,
        history_start=settings.history_start,
        as_of=until,
    )


def _event(action: CorporateAction) -> dict[str, Any]:
    values = action.model_dump(mode="json")
    return {"ex_date": values["ex_date"], **{name: values[name] for name in _EVENT_FIELDS}}


def _suspect_reasons(
    forecast: Forecast, evidence: SymbolEvidence, raw_t: float, target: date, tolerance: float
) -> list[str]:
    reasons = []
    if abs(raw_t / forecast.ref_close - 1) > tolerance:
        reasons.append(
            f"close thô ngày {forecast.as_of_date} hiện là {raw_t:g}, lệch ref_close "
            f"{forecast.ref_close:g} quá {tolerance:.2%}: nguồn có thể đã sửa dữ liệu quá khứ"
        )
    revised = sorted({i.day for i in revisions_during(forecast, target, evidence.revisions)})
    if revised:
        days = ", ".join(str(day) for day in revised)
        reasons.append(f"nguồn đã sửa giá trong khoảng chờ: {days}")
    start = forecast.as_of_date
    jumps = sorted(
        {i.date for i in evidence.issues if i.rule == "Q_PRICE_JUMP" and start < i.date <= target}
    )
    if jumps:
        days = ", ".join(str(day) for day in jumps)
        reasons.append(f"Q_PRICE_JUMP trong khoảng chờ: {days}")
    gaps = sorted(
        {
            m.change_date
            for m in evidence.mismatches
            if m.kind == "price_mismatch" and start < m.change_date <= target
        }
    )
    if gaps:
        days = ", ".join(str(day) for day in gaps)
        reasons.append(f"price_mismatch (nghi thiếu sự kiện doanh nghiệp) trong khoảng chờ: {days}")
    return reasons


def score_forecast(
    forecast: Forecast,
    signals: Sequence[Signal],
    evidence: SymbolEvidence,
    *,
    settings: ScoringSettings,
    calendar: TradingCalendar,
    indicators: IndicatorProvider,
    data_day: date,
    run_id: str,
    code_version: str,
    code_dirty: bool,
    evaluated_at: datetime,
    cache: MutableMapping[tuple[str, date, str], SymbolLabels] | None = None,
) -> OutcomeBatch | Pending:
    """Kết quả của một dự báo, hoặc `Pending` nếu chưa đáo hạn hay chưa có giá ngày đích.

    `data_day` là ngày dữ liệu mới nhất của lần chạy; ngày đích phải không sau ngày này. `cache`
    được chuyển cho `live_baselines`.
    """
    forecast_id = forecast.forecast_id or ""
    as_of = forecast.as_of_date
    sessions_ahead = forecast.label_rule.horizon_sessions
    last_known = min(data_day, calendar.valid_through)
    later = (
        calendar.trading_days(as_of + timedelta(days=1), last_known) if as_of < last_known else []
    )
    if len(later) < sessions_ahead:
        return Pending(
            forecast_id,
            forecast.symbol,
            forecast.horizon,
            as_of,
            None,
            f"chưa đáo hạn: cần {sessions_ahead} phiên sau {as_of}, mới có {len(later)} phiên "
            f"đến {data_day}",
        )
    target = later[sessions_ahead - 1]
    snapshot: dict[str, Any] = {
        "latest_data_date": data_day.isoformat(),
        "ref_close": forecast.ref_close,
        "data_fingerprint": _fingerprint(evidence, settings, target),
    }

    def unevaluable(reason: str) -> OutcomeBatch:
        return OutcomeBatch(
            outcome=ForecastOutcome(
                forecast_id=forecast_id,
                status="unevaluable",
                reason=reason,
                target_date=target,
                thr=forecast.label_rule.thr,
                data_snapshot=snapshot,
                run_id=run_id,
                code_version=code_version,
                code_dirty=code_dirty,
                evaluated_at=evaluated_at,
            )
        )

    suspended = evidence.instrument.suspended_from
    if suspended is not None and suspended <= target:
        return unevaluable(f"mã tạm ngừng từ {suspended}, không sau ngày đích {target}")
    threshold = forecast.label_rule.thr
    if threshold is None:
        return unevaluable("dự báo không có ngưỡng nhãn (thr)")

    bars = evidence.bars
    if not (bars["date"] >= pd.Timestamp(target)).any():
        return Pending(
            forecast_id,
            forecast.symbol,
            forecast.horizon,
            as_of,
            target,
            f"chưa có giá từ ngày đích {target}",
        )
    raw = {day.date(): float(close) for day, close in zip(bars["date"], bars["close"], strict=True)}
    for needed, what in ((target, "ngày đích"), (as_of, "ngày dự báo")):
        if needed not in raw:
            return unevaluable(f"thiếu giá đúng {what} {needed} dù đã có giá sau ngày đích")

    adjusted = adjust_series(bars, evidence.actions, as_of=target)
    by_day = adjusted.set_index(adjusted["date"].dt.date)
    adj_t, adj_target = float(by_day.at[as_of, "close"]), float(by_day.at[target, "close"])
    change = adj_target / adj_t - 1
    snapshot |= {
        "raw_close_t": raw[as_of],
        "raw_close_target": raw[target],
        "adj_close_t": adj_t,
        "adj_close_target": adj_target,
        "adj_factor_t": float(by_day.at[as_of, "adj_factor"]),
        "adj_factor_target": float(by_day.at[target, "adj_factor"]),
        "events": [_event(a) for a in evidence.actions if as_of < a.ex_date <= target],
    }

    try:
        baselines_today = live_baselines(
            bars,
            evidence.actions,
            symbol=forecast.symbol,
            as_of=as_of,
            horizon=forecast.horizon,
            horizon_sessions=sessions_ahead,
            settings=settings,
            calendar=calendar,
            indicators=indicators,
            cache=cache,
        )
    except StockAnalysisError as error:
        return unevaluable(f"không dựng được baseline: chưa đủ nhãn học ({error})")

    actual = classify_return(change, threshold)
    reasons = _suspect_reasons(forecast, evidence, raw[as_of], target, settings.revision_tolerance)
    wanted = set(forecast.signals_ref)
    outcome = ForecastOutcome(
        forecast_id=forecast_id,
        status="suspect" if reasons else "ok",
        reason="; ".join(reasons) or None,
        target_date=target,
        period_return=change,
        thr=threshold,
        actual=actual,
        hit=forecast.label == actual,
        directional_hit=None if forecast.label == "SIDEWAYS" else forecast.label == actual,
        brier=_brier((forecast.p_up, forecast.p_side, forecast.p_down), actual),
        data_snapshot=snapshot,
        run_id=run_id,
        code_version=code_version,
        code_dirty=code_dirty,
        evaluated_at=evaluated_at,
    )
    return OutcomeBatch(
        outcome=outcome,
        signals=tuple(
            _signal_outcome(signal, actual) for signal in signals if signal.signal_id in wanted
        ),
        baselines=_baseline_outcomes(baselines_today, actual),
    )


def _same_number(old: float | None, new: float | None) -> bool:
    if old is None or new is None:
        return old is new
    return math.isclose(old, new, rel_tol=1e-9, abs_tol=1e-12)


def outcome_changed(old: ForecastOutcome, new: ForecastOutcome) -> bool:
    """Hai lần chấm của cùng một dự báo có khác nhau không (cho `--rescore`).

    So trạng thái, lý do, nhãn thực, các số và dấu vân tay dữ liệu; bỏ qua lần chạy và thời điểm.
    """
    same = (
        old.status == new.status
        and old.reason == new.reason
        and old.target_date == new.target_date
        and old.actual == new.actual
        and old.hit == new.hit
        and old.directional_hit == new.directional_hit
        and _same_number(old.thr, new.thr)
        and _same_number(old.period_return, new.period_return)
        and _same_number(old.brier, new.brier)
        and old.data_snapshot.get("data_fingerprint") == new.data_snapshot.get("data_fingerprint")
    )
    return not same
