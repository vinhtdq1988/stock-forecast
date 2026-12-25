"""Bảng tín hiệu và nhãn mô phỏng cho test phần tự học, sinh từ seed cố định.

Mỗi phương pháp có một “độ đúng”: với xác suất đó hướng tín hiệu là nhãn thật, còn lại là hướng
ngẫu nhiên. Độ đúng 0 là phương pháp ngẫu nhiên.
"""

from collections.abc import Mapping
from datetime import UTC, date, datetime
from typing import Any

import numpy as np
import pandas as pd

from stock_analysis.aggregators.weighted_vote import WeightedVote, WeightedVoteParams
from stock_analysis.backtest.refit import RefitResult, refit
from stock_analysis.config.schema import AggregatorConfig, LearningConfig

LABELS = ("UP", "SIDEWAYS", "DOWN")
DIRECTIONS = (1, 0, -1)
SESSIONS = [day.date() for day in pd.bdate_range("2021-01-04", periods=900)]
HORIZONS = {"h5": 5}
ACCURACY = {"coin": 0.0, "good": 0.5}
AGGREGATOR: Any = WeightedVote(WeightedVoteParams())
SETTINGS = AggregatorConfig(
    id="weighted_vote",
    params={},
    min_signals=1,
    p_min=0.4,
    agreement_min=0.0,
    key_level_merge_pct=0.5,
    max_key_levels=3,
)


def tables(
    days: int = 500,
    *,
    accuracy: Mapping[str, float] = ACCURACY,
    horizons: Mapping[str, int] = HORIZONS,
    symbols: tuple[str, ...] = ("AAA", "BBB"),
    seed: int = 1,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """`(tín hiệu, nhãn)` của `days` phiên đầu."""
    rng = np.random.default_rng(seed)
    signals: list[dict[str, Any]] = []
    labels: list[dict[str, Any]] = []
    for symbol in symbols:
        for horizon, sessions in horizons.items():
            for position in range(days):
                actual = int(rng.choice(3, p=(0.35, 0.35, 0.30)))
                key = {"symbol": symbol, "horizon": horizon, "as_of_date": SESSIONS[position]}
                labels.append(
                    {
                        **key,
                        "target_date": SESSIONS[position + sessions],
                        "actual": LABELS[actual],
                        "status": "ok",
                    }
                )
                for name, chance in accuracy.items():
                    guess = actual if rng.random() < chance else int(rng.integers(3))
                    direction = DIRECTIONS[guess]
                    signals.append(
                        {
                            **key,
                            "analyzer_id": name,
                            "direction": direction,
                            # Quá tự tin: điểm thô khoảng 0,87 trong khi đúng khoảng 0,67.
                            "strength": 0.9 if direction else 0.0,
                            "confidence": 0.9 if direction else 0.0,
                            "p_up": np.nan,
                            "p_side": np.nan,
                            "p_down": np.nan,
                        }
                    )
    return pd.DataFrame(signals), pd.DataFrame(labels)


def learning(**changes: Any) -> LearningConfig:
    values: dict[str, Any] = {"enabled": True, "max_weight_delta": 0.5, "weight_bounds": (0.02, 1)}
    return LearningConfig.model_validate({**values, **changes})


def learn(signals: pd.DataFrame, labels: pd.DataFrame, **changes: Any) -> RefitResult:
    """Gọi `refit` với mốc `T` ở phiên 480 và khoảng cách an toàn 5 phiên."""
    names = sorted(set(signals["analyzer_id"]))
    values: dict[str, Any] = {
        "model_spec_version": "spec",
        "cutoff": SESSIONS[480],
        "known_until": SESSIONS[475],
        "locked": [],
        "parent": None,
        "initial_weights": dict.fromkeys(names, 1.0),
        "horizons": HORIZONS,
        "aggregator": AGGREGATOR,
        "settings": SETTINGS,
        "learning": learning(),
        "run_id": "run",
        "code_version": "code",
        "created_at": datetime(2024, 6, 1, tzinfo=UTC),
    }
    return refit(signals, labels, **{**values, **changes})


def day(position: int) -> date:
    return SESSIONS[position]
