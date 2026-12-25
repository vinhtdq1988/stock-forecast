"""Thống kê từng mô hình nến và mô hình giá (FR-028).

Đọc bảng tín hiệu của engine: cột `tags` là các mã sự kiện (`metadata["events"]`), `fwd_return` là
lợi suất tương lai, chỉ để chấm điểm. “Theo hướng” nghĩa là lợi suất nhân với hướng của mô hình.
Hàm thuần, không đọc kho, không ghi file; hiệu chỉnh Holm làm chung với ablation.
"""

from collections.abc import Mapping
from typing import Any

import numpy as np
import pandas as pd

from stock_analysis.backtest.bootstrap import interval
from stock_analysis.backtest.significance import block_permutations, day_weights
from stock_analysis.config.schema import BootstrapConfig, SignificanceConfig


def _ratio(top: np.ndarray, bottom: np.ndarray) -> np.ndarray:
    found: np.ndarray = np.full(top.shape, np.nan)
    np.divide(top, bottom, out=found, where=bottom > 0)
    return found


def _entry(
    returns: np.ndarray,
    events: np.ndarray,
    direction: int,
    *,
    weights: np.ndarray,
    mapping: np.ndarray,
    confidence: float,
    min_occurrences: int,
) -> dict[str, Any]:
    """`returns` và `events` có dạng (ngày, mã); ô không có lợi suất là `NaN`."""
    known = ~np.isnan(returns)
    chosen = events & known
    occurrences = int(chosen.sum())
    entry: dict[str, Any] = {
        "direction": direction,
        "occurrences": occurrences,
        "enough": occurrences >= min_occurrences,
        "hit_rate": None,
        "mean_return": None,
        "excess": None,
        "ci": None,
        "p": None,
    }
    if not occurrences or not direction:
        return entry
    directed = np.where(known, returns * direction, 0.0)
    observed = float(directed[chosen].mean())
    entry["hit_rate"] = float((directed[chosen] > 0).mean())
    entry["mean_return"] = observed
    entry["excess"] = observed - float(directed[known].mean())
    pattern = _ratio(weights @ (directed * chosen).sum(axis=1), weights @ chosen.sum(axis=1))
    base = _ratio(weights @ directed.sum(axis=1), weights @ known.sum(axis=1))
    entry["ci"] = interval(pattern - base, confidence)
    if not entry["enough"]:
        return entry
    # Hoán vị khối ngày của lợi suất; mọi mã dùng cùng một ánh xạ ngày.
    at_least = 0
    for row in mapping:
        usable = events & known[row]
        total = int(usable.sum())
        at_least += bool(total) and float(directed[row][usable].sum()) / total >= observed
    entry["p"] = (1 + at_least) / (len(mapping) + 1)
    return entry


def pattern_stats(
    signals: pd.DataFrame,
    *,
    directions: Mapping[str, int],
    horizon_sessions: Mapping[str, int],
    bootstrap: BootstrapConfig,
    significance: SignificanceConfig,
    seed: int,
) -> dict[str, dict[str, dict[str, Any]]]:
    """Số liệu theo (khung, mã mô hình). `directions` cho hướng (1, −1, 0) của từng mã.

    Nền là trung bình theo hướng của mọi (ngày, mã). Mã không có hướng chỉ được đếm; mã dưới
    `min_occurrences` không có `p`, nên không vào số kiểm định `m`.
    """
    found: dict[str, dict[str, dict[str, Any]]] = {}
    for horizon, part in signals.groupby("horizon"):
        name = str(horizon)
        if name not in horizon_sessions:
            continue
        cells = part.drop_duplicates(["as_of_date", "symbol"])
        returns = cells.pivot(index="as_of_date", columns="symbol", values="fwd_return")
        values = returns.to_numpy(dtype=float)
        occurred: dict[str, np.ndarray] = {}
        tagged = part[part["tags"] != ""]
        for symbol, day, tags in zip(
            tagged["symbol"], tagged["as_of_date"], tagged["tags"], strict=True
        ):
            position = returns.index.get_loc(day), returns.columns.get_loc(symbol)
            for code in str(tags).split(","):
                occurred.setdefault(code, np.zeros(values.shape, dtype=bool))[position] = True
        sessions = horizon_sessions[name]
        block = bootstrap.block_multiple * sessions
        weights = day_weights(len(values), block=block, samples=bootstrap.samples, seed=seed)
        mapping = block_permutations(
            len(values), block=block, permutations=significance.permutations, seed=seed
        )
        found[name] = {
            code: _entry(
                values,
                occurred[code],
                directions.get(code, 0),
                weights=weights,
                mapping=mapping,
                confidence=bootstrap.confidence,
                min_occurrences=significance.min_occurrences,
            )
            for code in sorted(occurred)
        }
    return found


def pending_tests(stats: Mapping[str, Mapping[str, dict[str, Any]]]) -> list[dict[str, Any]]:
    """Các mục có `p`, để hiệu chỉnh Holm chung với mọi kiểm định khác của lần chạy."""
    return [entry for codes in stats.values() for entry in codes.values() if entry["p"] is not None]
