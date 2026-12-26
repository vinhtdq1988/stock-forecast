"""Ablation: bỏ từng phương pháp rồi đo xem dự báo tốt lên hay xấu đi (FR-027).

Engine ghi tín hiệu một lần (`backtest/engine.py`). File này dựng lại tín hiệu, gộp lại cho từng
biến thể bằng chính bộ tổng hợp đang cấu hình (`aggregator.combine` thật), rồi đo chênh lệch.
Không đọc kho và không ghi file.

Δ dương nghĩa là phương pháp có ích: Δ của độ chính xác cân bằng và của tỷ lệ đúng hướng là
(đủ bộ) trừ (bỏ phương pháp); Δ của Brier tính ngược dấu, (bỏ phương pháp) trừ (đủ bộ), vì
Brier càng thấp càng tốt. Quy tắc kiểm định nằm ở `plan.md`, mục “Quy tắc kiểm định”.
"""

import math
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from functools import partial
from typing import Any

import numpy as np
import pandas as pd

from stock_analysis.aggregators.frame import decide_label
from stock_analysis.backtest.bootstrap import interval
from stock_analysis.backtest.significance import (
    block_permutation_p,
    day_weights,
    holm,
    paired_bootstrap_p,
)
from stock_analysis.backtest.training import CLASSES
from stock_analysis.config.schema import AggregatorConfig, BootstrapConfig, SignificanceConfig
from stock_analysis.core.forecasting import combine_signals
from stock_analysis.core.learned import LearnedParams
from stock_analysis.core.models import Probs, Reason, Signal
from stock_analysis.core.ports import Aggregator, AggregatorExtras
from stock_analysis.core.regime import RegimeHistory

Key = tuple[str, str, date]

_SIDEWAYS = CLASSES.index("SIDEWAYS")
_CODE = {label: index for index, label in enumerate(CLASSES)}
# Tín hiệu dựng lại không còn lý do gốc; tín hiệu có hướng bắt buộc có một lý do.
_REPLAY_REASON = Reason(code="REPLAY", text="Tín hiệu dựng lại từ bảng đã ghi")


def _day(value: Any) -> date:
    found: date = pd.Timestamp(value).date()
    return found


def _number(value: float) -> float | None:
    return None if math.isnan(value) else float(value)


def replay_signals(signals: pd.DataFrame) -> dict[Key, list[Signal]]:
    """Dựng lại `Signal` một lần cho mọi dòng của bảng tín hiệu, gom theo (mã, khung, ngày)."""
    found: dict[Key, list[Signal]] = {}
    columns = [
        signals[name].to_numpy()
        for name in ("symbol", "horizon", "analyzer_id", "direction", "strength", "confidence")
    ]
    days = [_day(value) for value in signals["as_of_date"]]
    probs = signals[["p_up", "p_side", "p_down"]].to_numpy(dtype=float)
    for index, (symbol, horizon, analyzer, direction, strength, confidence) in enumerate(
        zip(*columns, strict=True)
    ):
        direction = int(direction)
        signal = Signal(
            symbol=str(symbol),
            as_of_date=days[index],
            analyzer_id=str(analyzer),
            analyzer_version="replay",
            horizon=str(horizon),
            direction=direction,  # type: ignore[arg-type]  # Pydantic kiểm lại giá trị -1, 0, 1
            strength=float(strength),
            confidence=float(confidence),
            probs=None
            if np.isnan(probs[index]).any()
            else Probs(up=probs[index, 0], side=probs[index, 1], down=probs[index, 2]),
            rationale=(_REPLAY_REASON,) if direction else (),
        )
        found.setdefault((signal.symbol, signal.horizon, days[index]), []).append(signal)
    return found


def recombine(
    forecasts: pd.DataFrame,
    replayed: Mapping[Key, Sequence[Signal]],
    *,
    aggregator: Aggregator,
    weights: Mapping[str, float],
    settings: AggregatorConfig,
    analyzers: Collection[str] | None = None,
    params: LearnedParams | None = None,
    regimes: RegimeHistory | None = None,
) -> pd.DataFrame:
    """Dự báo của một biến thể, mỗi dòng của `forecasts` một dòng, cùng thứ tự.

    `params` và `regimes` chỉ tới tay cách tổng hợp khai báo `needs_extras`; bộ hiệu chỉnh trong
    `params` không được áp ở đây.

    `analyzers` là các phương pháp được giữ; `None` là giữ hết. Cột trả về: khóa, `p_up`,
    `p_side`, `p_down`, `label`, `uncertain`, `confidence`, `agreement`.
    """
    rows = []
    for symbol, horizon, as_of in zip(
        forecasts["symbol"], forecasts["horizon"], forecasts["as_of_date"], strict=True
    ):
        day = _day(as_of)
        signals = [
            signal
            for signal in replayed.get((str(symbol), str(horizon), day), ())
            if analyzers is None or signal.analyzer_id in analyzers
        ]
        extras = AggregatorExtras(None if regimes is None else regimes.at(day), params)
        combination = combine_signals(aggregator, signals, weights, extras)
        decision = decide_label(
            signals,
            combination,
            min_signals=settings.min_signals,
            p_min=settings.p_min,
            agreement_min=settings.agreement_min,
        )
        rows.append(
            {
                "symbol": symbol,
                "horizon": horizon,
                "as_of_date": as_of,
                "p_up": combination.p_up,
                "p_side": combination.p_side,
                "p_down": combination.p_down,
                "label": decision.label,
                "uncertain": decision.uncertain,
                "confidence": decision.confidence,
                "agreement": decision.agreement,
            }
        )
    return pd.DataFrame(rows)


@dataclass(frozen=True)
class _Tally:
    """Số đếm theo ngày của một biến thể; mọi chỉ số của một mẫu bootstrap là tổng có trọng số."""

    valid: np.ndarray  # (ngày,) số mã có nhãn thật
    brier: np.ndarray  # (ngày,) tổng Brier các mã có nhãn
    total: np.ndarray  # (ngày, 3) số mã theo nhãn thật
    hit: np.ndarray  # (ngày, 3) số mã đoán đúng theo nhãn thật
    directed: np.ndarray  # (ngày,) số dự báo tăng hoặc giảm có nhãn thật
    directed_hit: np.ndarray  # (ngày,) trong đó đúng nhãn


def _tally(points: np.ndarray, predicted: np.ndarray, actual: np.ndarray) -> _Tally:
    """`points` có dạng (ngày, mã, 3); `predicted` và `actual` (ngày, mã), nhãn thiếu là −1."""
    valid = actual >= 0
    target = np.eye(len(CLASSES))[np.where(valid, actual, 0)]
    brier = (((points - target) ** 2).sum(axis=-1) * valid).sum(axis=1)
    classes = range(len(CLASSES))
    total = np.stack([(actual == c).sum(axis=1) for c in classes], axis=1)
    hit = np.stack([((actual == c) & (predicted == c)).sum(axis=1) for c in classes], axis=1)
    directed = valid & (predicted != _SIDEWAYS)
    return _Tally(
        valid.sum(axis=1).astype(float),
        brier,
        total.astype(float),
        hit.astype(float),
        directed.sum(axis=1).astype(float),
        (directed & (predicted == actual)).sum(axis=1).astype(float),
    )


def _ratio(top: np.ndarray, bottom: np.ndarray) -> np.ndarray:
    found: np.ndarray = np.full(top.shape, np.nan)
    np.divide(top, bottom, out=found, where=bottom > 0)
    return found


@dataclass(frozen=True)
class _Measures:
    """Mỗi mảng có một giá trị cho mỗi hàng của bảng trọng số."""

    brier: np.ndarray
    balanced_accuracy: np.ndarray
    hit_rate: np.ndarray


def _measures(tally: _Tally, weights: np.ndarray) -> _Measures:
    recalls = np.stack(
        [_ratio(weights @ tally.hit[:, c], weights @ tally.total[:, c]) for c in range(3)], axis=1
    )
    known = ~np.isnan(recalls)
    count = known.sum(axis=1)
    balanced = _ratio(np.where(known, recalls, 0.0).sum(axis=1), count.astype(float))
    return _Measures(
        _ratio(weights @ tally.brier, weights @ tally.valid),
        balanced,
        _ratio(weights @ tally.directed_hit, weights @ tally.directed),
    )


@dataclass(frozen=True)
class _Variant:
    tally: _Tally
    predicted: np.ndarray


def _variant(
    rows: pd.DataFrame,
    replayed: Mapping[Key, Sequence[Signal]],
    actual: np.ndarray,
    *,
    aggregator: Aggregator,
    weights: Mapping[str, float],
    settings: AggregatorConfig,
    analyzers: Collection[str],
) -> _Variant:
    found = recombine(
        rows,
        replayed,
        aggregator=aggregator,
        weights=weights,
        settings=settings,
        analyzers=analyzers,
    )
    shape = actual.shape
    points = found[["p_up", "p_side", "p_down"]].to_numpy(dtype=float).reshape(*shape, 3)
    predicted = np.array([_CODE[label] for label in found["label"]]).reshape(shape)
    return _Variant(_tally(points, predicted, actual), predicted)


def _common_rows(forecasts: pd.DataFrame, horizon: str) -> pd.DataFrame:
    """Dòng của các ngày mà mọi mã đều có dự báo, xếp theo (ngày, mã)."""
    part = forecasts[forecasts["horizon"] == horizon]
    symbols = part["symbol"].nunique()
    counts = part.groupby("as_of_date")["symbol"].nunique()
    chosen = counts[counts == symbols].index
    common = part[part["as_of_date"].isin(chosen)]
    return common.sort_values(["as_of_date", "symbol"], kind="stable").reset_index(drop=True)


def _delta(value: float, samples: np.ndarray, confidence: float) -> dict[str, Any]:
    return {"value": _number(value), "ci": interval(samples, confidence)}


def _gap(left: Mapping[str, float | None], right: Mapping[str, float | None], name: str) -> float:
    """`left − right` của một chỉ số; không tính được thì `NaN`."""
    first, second = left[name], right[name]
    return math.nan if first is None or second is None else first - second


def _point(tally: _Tally) -> dict[str, float | None]:
    measures = _measures(tally, np.ones((1, len(tally.valid))))
    return {
        "brier": _number(float(measures.brier[0])),
        "balanced_accuracy": _number(float(measures.balanced_accuracy[0])),
        "hit_rate": _number(float(measures.hit_rate[0])),
    }


def contributions(
    forecasts: pd.DataFrame,
    signals: pd.DataFrame,
    *,
    aggregator: Aggregator,
    weights: Mapping[str, float],
    settings: AggregatorConfig,
    horizon_sessions: Mapping[str, int],
    bootstrap: BootstrapConfig,
    significance: SignificanceConfig,
    seed: int,
    skipped: Mapping[str, str] | None = None,
    extra_tests: Sequence[dict[str, Any]] = (),
) -> dict[str, Any]:
    """Đóng góp của từng phương pháp theo từng khung, kèm khoảng tin cậy và p đã hiệu chỉnh.

    `skipped` là các phương pháp lỗi (id → lý do): bị bỏ qua, không tạo kiểm định nào. Mọi biến
    thể của một khung dùng chung một bộ trọng số ngày; `p` của cả lần chạy được hiệu chỉnh cùng
    nhau, và `m` là số kiểm định thật sự có `p`. `extra_tests` là các kiểm định khác của cùng lần
    chạy (mô hình nến): mỗi mục có `p`, được ghi thêm `p_adj` và `significant` tại chỗ.
    """
    left_out = dict(skipped or {})
    ids = sorted(set(signals["analyzer_id"]) - set(left_out))
    replayed = replay_signals(signals[signals["analyzer_id"].isin(ids)])
    horizons: dict[str, dict[str, Any]] = {}
    tests: list[tuple[dict[str, Any], float]] = []
    for horizon in sorted(set(forecasts["horizon"]) & set(horizon_sessions)):
        rows = _common_rows(forecasts, horizon)
        if rows.empty or not ids:
            continue
        symbols = rows["symbol"].nunique()
        days = len(rows) // symbols
        sessions = horizon_sessions[horizon]
        block = bootstrap.block_multiple * sessions
        table = day_weights(days, block=block, samples=bootstrap.samples, seed=seed)
        codes = {str(label): code for label, code in _CODE.items()}
        actual = np.array([codes.get(str(label), -1) for label in rows["actual"]]).reshape(
            days, symbols
        )

        build = partial(
            _variant,
            rows,
            replayed,
            actual,
            aggregator=aggregator,
            weights=weights,
            settings=settings,
        )
        full = build(analyzers=ids)
        base = _measures(full.tally, table)
        whole = _point(full.tally)
        drop: dict[str, Any] = {}
        solo: dict[str, Any] = {}
        for analyzer in ids:
            without = build(analyzers=[other for other in ids if other != analyzer])
            other = _measures(without.tally, table)
            point = _point(without.tally)
            # Brier tính ngược dấu để Δ dương luôn là có ích.
            brier = other.brier - base.brier
            accuracy = base.balanced_accuracy - other.balanced_accuracy
            direct = base.hit_rate - other.hit_rate
            confidence = bootstrap.confidence
            entry: dict[str, Any] = {
                "brier": _delta(_gap(point, whole, "brier"), brier, confidence),
                "balanced_accuracy": _delta(
                    _gap(whole, point, "balanced_accuracy"), accuracy, confidence
                ),
                "hit_rate": _delta(_gap(whole, point, "hit_rate"), direct, confidence),
            }
            entry["balanced_accuracy"]["p"] = paired_bootstrap_p(accuracy)
            tests.append((entry["balanced_accuracy"], entry["balanced_accuracy"]["p"]))
            drop[analyzer] = entry

            alone = build(analyzers=[analyzer])
            result: dict[str, Any] = _point(alone.tally)
            result["n_effective"] = round(days / block, 2)
            result["p"] = block_permutation_p(
                alone.predicted,
                actual,
                block=block,
                horizon=sessions,
                permutations=significance.permutations,
                seed=seed,
            )
            tests.append((result, result["p"]))
            solo[analyzer] = result

        negative = [
            name
            for name, entry in drop.items()
            if entry["balanced_accuracy"]["value"] is not None
            and entry["balanced_accuracy"]["value"] < 0
        ]
        clearly = [
            name
            for name in negative
            if drop[name]["balanced_accuracy"]["ci"] is not None
            and drop[name]["balanced_accuracy"]["ci"][1] < 0
        ]
        horizons[horizon] = {
            "n_days": days,
            "block": block,
            "full": _point(full.tally),
            "solo": solo,
            "drop": drop,
            "negative": negative,
            "clearly_negative": clearly,
            "correlation": signal_correlation(signals[signals["analyzer_id"].isin(ids)]).get(
                horizon
            ),
        }

    tests += [(entry, entry["p"]) for entry in extra_tests]
    adjusted = holm([p for _, p in tests])
    for (entry, _), value in zip(tests, adjusted, strict=True):
        entry["p_adj"] = value
        entry["significant"] = value < significance.alpha
    for found in horizons.values():
        for entry in found["drop"].values():
            entry["significant"] = entry["balanced_accuracy"]["p_adj"] < significance.alpha
    return {
        "horizons": horizons,
        "m": len(tests),
        "alpha": significance.alpha,
        "skipped": left_out,
    }


def signal_correlation(signals: pd.DataFrame) -> dict[str, dict[str, Any]]:
    """Tương quan Pearson giữa điểm có dấu (hướng × độ mạnh × độ tin cậy) của các phương pháp.

    Theo từng khung, chỉ tính trên các (mã, ngày) mà mọi phương pháp đều có tín hiệu. Chuỗi
    hằng cho tương quan không xác định (`None`).
    """
    found: dict[str, dict[str, Any]] = {}
    scored = signals.assign(
        score=signals["direction"] * signals["strength"] * signals["confidence"]
    )
    for horizon, part in scored.groupby("horizon"):
        table = part.pivot_table(
            index=["symbol", "as_of_date"], columns="analyzer_id", values="score", aggfunc="first"
        ).dropna()
        ids = sorted(str(name) for name in table.columns)
        matrix: list[list[float | None]]
        if len(table) < 2:
            matrix = [[None for _ in ids] for _ in ids]
        else:
            with np.errstate(invalid="ignore", divide="ignore"):
                values = np.corrcoef(table[ids].to_numpy(dtype=float), rowvar=False)
            values = np.atleast_2d(values)
            matrix = [[_number(float(x)) for x in line] for line in values]
        found[str(horizon)] = {"ids": ids, "matrix": matrix}
    return found


def rank(solo: Mapping[str, Mapping[str, float | None]]) -> list[str]:
    """Xếp hạng từng phương pháp đứng một mình theo độ chính xác cân bằng, cao nhất trước.

    Không tính được thì xếp cuối; bằng nhau thì theo `id`.
    """

    def key(name: str) -> tuple[int, float, str]:
        value = solo[name].get("balanced_accuracy")
        return (1, 0.0, name) if value is None else (0, -value, name)

    return sorted(solo, key=key)
