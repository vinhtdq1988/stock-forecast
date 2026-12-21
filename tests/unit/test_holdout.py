"""Cửa sổ khóa: cắt dữ liệu trước khi vào engine, và mở từng cửa sổ một."""

from datetime import UTC, date, datetime

import pandas as pd
import pytest

from stock_analysis.backtest.holdout import (
    SymbolData,
    cut_data,
    cut_table,
    next_locked_window,
    open_holdout,
)
from stock_analysis.backtest.windows import EvaluationWindow
from stock_analysis.config.schema import LabelsConfig
from stock_analysis.core.adjustment.series import adjust_series
from stock_analysis.core.errors import ConfigError
from stock_analysis.core.labels import make_labels
from stock_analysis.core.models import CorporateAction, HoldoutUsage, Instrument
from tests.helpers.backtest_world import calendar, synthetic_bars

CUTOFF = date(2020, 2, 28)
NOW = datetime(2026, 12, 20, tzinfo=UTC)
LABELS = LabelsConfig(horizons={"h5": 5}, method="fixed", k=0.5, fixed_pct={"h5": 0.02})


def symbol_data(actions: tuple[CorporateAction, ...] = ()) -> SymbolData:
    days = calendar().trading_days(date(2020, 1, 2), date(2020, 4, 29))
    return SymbolData(
        instrument=Instrument(symbol="AAA", exchange="HOSE", sector="bank"),
        bars=synthetic_bars(days, seed=1).assign(symbol="AAA"),
        actions=actions,
    )


def dividend(day: date) -> CorporateAction:
    return CorporateAction(
        symbol="AAA", ex_date=day, type="cash_dividend", amount=1_000.0, source="manual"
    )


def labels_of(data: SymbolData) -> pd.Series:
    adjusted = adjust_series(data.bars, data.actions, as_of=CUTOFF)
    return make_labels(
        adjusted, "h5", labels=LABELS, calendar=calendar(), atr14=adjusted["close"] * 0
    )


def test_data_stops_at_the_cutoff_and_labels_across_it_are_empty() -> None:
    cut = cut_data(symbol_data((dividend(date(2020, 2, 3)),)), CUTOFF)

    assert cut.bars["date"].max() == pd.Timestamp(CUTOFF)
    assert [a.ex_date for a in cut.actions] == [date(2020, 2, 3)]
    labels = labels_of(cut)
    assert labels.iloc[-5:].isna().all()
    assert labels.iloc[:-5].notna().all()


def test_a_table_without_rows_after_the_cutoff_is_unchanged() -> None:
    bars = symbol_data().bars

    pd.testing.assert_frame_equal(cut_table(bars, date(2020, 12, 31)), bars)


def test_an_event_after_the_cutoff_changes_neither_data_nor_labels() -> None:
    plain = cut_data(symbol_data(), CUTOFF)
    later = cut_data(symbol_data((dividend(date(2020, 3, 16)),)), CUTOFF)

    pd.testing.assert_frame_equal(later.bars, plain.bars)
    assert later.actions == plain.actions == ()
    pd.testing.assert_series_equal(labels_of(later), labels_of(plain))


def window(name: str, month: int, status: str) -> EvaluationWindow:
    start = date(2020, month, 1)
    return EvaluationWindow(name, start, date(2020, month, 28), 20, status)  # type: ignore[arg-type]  # trạng thái là chuỗi trong test


WINDOWS = [
    window("2020-01", 1, "reusable"),
    window("2020-02", 2, "consumed"),
    window("2020-03", 3, "locked"),
    window("2020-04", 4, "locked"),
]


class Ledger:
    """Chỉ giữ phần sổ mà việc mở cửa sổ dùng tới."""

    def __init__(self) -> None:
        self.opened: list[HoldoutUsage] = []

    def record_holdout(self, usage: HoldoutUsage) -> HoldoutUsage:
        self.opened.append(usage)
        return usage


def test_the_earliest_locked_window_is_opened_and_recorded() -> None:
    ledger = Ledger()

    found, remaining = open_holdout(
        WINDOWS,
        repository=ledger,  # type: ignore[arg-type]  # sổ ghi giả thay repository
        experiment_id="phase1",
        run_id="run",
        config_version="cfg",
        now=NOW,
    )

    assert (found.window_id, found.status, remaining) == ("2020-03", "consumed", 1)
    assert ledger.opened == [
        HoldoutUsage(
            window_id="2020-03",
            experiment_id="phase1",
            run_id="run",
            config_version="cfg",
            opened_at=NOW,
        )
    ]


def test_nothing_left_to_open_is_refused() -> None:
    with pytest.raises(ConfigError, match="khóa"):
        next_locked_window(WINDOWS[:2])
