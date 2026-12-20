"""Cửa sổ khóa (holdout): cắt dữ liệu và mở từng cửa sổ một (F7.01).

Dữ liệu được cắt tại ngày cuối của cửa sổ cuối cùng được chạy, **trước khi** vào engine. Nhờ
vậy bước sau có lỗi cũng không đọc được cửa sổ còn khóa, và nhãn vắt sang đó tự thành trống.
"""

from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import date, datetime

import pandas as pd

from stock_analysis.backtest.windows import EvaluationWindow
from stock_analysis.core.errors import ConfigError
from stock_analysis.core.models import CorporateAction, HoldoutUsage, Instrument
from stock_analysis.core.ports import ExperimentRepository


@dataclass(frozen=True)
class SymbolData:
    """Giá gốc và sự kiện của một mã."""

    instrument: Instrument
    bars: pd.DataFrame
    actions: tuple[CorporateAction, ...]


def cut_table(table: pd.DataFrame, cutoff: date) -> pd.DataFrame:
    """Các dòng có ngày không sau `cutoff`."""
    return table[table["date"] <= pd.Timestamp(cutoff)].reset_index(drop=True)


def cut_data(data: SymbolData, cutoff: date) -> SymbolData:
    """Bỏ giá và sự kiện sau `cutoff`."""
    return SymbolData(
        instrument=data.instrument,
        bars=cut_table(data.bars, cutoff),
        actions=tuple(action for action in data.actions if action.ex_date <= cutoff),
    )


def next_locked_window(windows: Sequence[EvaluationWindow]) -> EvaluationWindow:
    """Cửa sổ khóa sớm nhất chưa mở."""
    for window in windows:
        if window.status == "locked":
            return window
    raise ConfigError("Không còn cửa sổ khóa nào để mở")


def open_holdout(
    windows: Sequence[EvaluationWindow],
    *,
    repository: ExperimentRepository,
    experiment_id: str,
    run_id: str,
    config_version: str,
    now: datetime,
) -> tuple[EvaluationWindow, int]:
    """Ghi lần mở của cửa sổ khóa sớm nhất; trả cửa sổ đó và số cửa sổ khóa còn lại.

    Gọi **trước khi** đọc dữ liệu của cửa sổ: lần chạy bị ngắt thì cửa sổ vẫn tính là đã mở.
    """
    window = next_locked_window(windows)
    repository.record_holdout(
        HoldoutUsage(
            window_id=window.window_id,
            experiment_id=experiment_id,
            run_id=run_id,
            config_version=config_version,
            opened_at=now,
        )
    )
    remaining = sum(1 for item in windows if item.status == "locked") - 1
    return replace(window, status="consumed"), remaining
