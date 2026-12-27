"""Đổi mọi dữ liệu sau phiên *t* không được đổi lệnh đã quyết định đến *t* (constitution I)."""

import numpy as np
import pandas as pd
import pytest

from stock_analysis.backtest.simulation import Decision, SymbolInput, prepare, simulate
from stock_analysis.config.schema import SimulationConfig, VariantConfig
from stock_analysis.config.trading_rules import parse_trading_rules
from stock_analysis.core.extra_data import BreadthDay
from tests.helpers.backtest_world import synthetic_bars
from tests.unit.test_simulation import table, weekdays

CONFIG = SimulationConfig()
DAYS = weekdays(pd.Timestamp("2020-01-01").date(), 260)
SESSIONS = DAYS[100:]
SYMBOLS = ("AAA", "BBB", "CCC")
LABELS = ("UP", "UP", "SIDEWAYS", "DOWN")


def decisions(variant: VariantConfig, *, changed_after: int | None) -> tuple[Decision, ...]:
    """Lệnh đã quyết định; `changed_after` thay mọi dữ liệu sau phiên đó bằng dữ liệu khác."""
    rng = np.random.default_rng(5)
    other = np.random.default_rng(99)
    cut = len(DAYS) if changed_after is None else 100 + changed_after + 1

    def mixed(frame: pd.DataFrame) -> pd.DataFrame:
        frame = frame.copy()
        for name in ("open", "high", "low", "close"):
            frame.loc[cut:, name] *= 0.9
        frame["volume"] = frame["volume"].astype("float64")
        frame.loc[cut:, "volume"] *= 0.001
        return frame

    inputs = []
    for number, symbol in enumerate(SYMBOLS):
        chosen = [LABELS[i] for i in rng.integers(0, len(LABELS), len(DAYS))]
        replaced = [LABELS[i] for i in other.integers(0, len(LABELS), len(DAYS))]
        labels = {day: (chosen if i < cut else replaced)[i] for i, day in enumerate(DAYS)}
        bars = mixed(synthetic_bars(DAYS, seed=number))
        inputs.append(SymbolInput(symbol, "HOSE", "bank", bars, (), labels))
    breadth = [
        BreadthDay(day, int(count) if i < cut else 1, 100, 0)
        for i, (day, count) in enumerate(zip(DAYS, rng.integers(60, 160, len(DAYS)), strict=True))
    ]
    market = prepare(
        inputs,
        sessions=SESSIONS,
        rules=parse_trading_rules(table()),
        config=CONFIG,
        index_bars=mixed(synthetic_bars(DAYS, seed=9)),
        breadth=breadth,
    )
    return simulate(market, config=CONFIG, variant=variant, cost=CONFIG.costs[1]).decisions


@pytest.mark.parametrize("variant", CONFIG.variants, ids=lambda item: item.name)
def test_later_data_never_changes_an_earlier_decision(variant: VariantConfig) -> None:
    whole = decisions(variant, changed_after=None)

    for at in (40, 90, 130):
        day = SESSIONS[at]
        known = [item for item in whole if item.day <= day]
        changed = decisions(variant, changed_after=at)
        assert len(known) >= 5, "kịch bản phải có lệnh thì phép kiểm mới có nghĩa"
        assert [item for item in changed if item.day <= day] == known
        assert changed != whole
