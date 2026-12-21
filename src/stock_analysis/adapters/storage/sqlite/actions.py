"""Cài `ActionRepository` trên SQLite: sự kiện, giá tự điều chỉnh và chỗ lệch."""

from collections.abc import Sequence

import pandas as pd

from stock_analysis.adapters.storage.sqlite.bars import (
    _DAILY,
    _HISTORY,
    _UPSERT_DAILY,
    _insert,
    _rows,
    _typed,
)
from stock_analysis.adapters.storage.sqlite.connection import SqliteDatabase, transaction
from stock_analysis.core.bar_merge import BarChanges
from stock_analysis.core.models import AdjustmentMismatch, CorporateAction

_ACTION = (
    "symbol",
    "ex_date",
    "type",
    "seq",
    "ratio",
    "amount",
    "price",
    "factor",
    "source",
    "source_ref",
    "verified",
)
_ADJUSTED = (
    "symbol",
    "date",
    "adj_factor",
    "vol_factor",
    "open",
    "high",
    "low",
    "close",
    "volume",
)
_MISMATCH = (
    "symbol",
    "change_date",
    "kind",
    "own_factor",
    "source_factor",
    "affected_sessions",
    "explanation",
)


class SqliteActions(SqliteDatabase):
    """Lưu sự kiện doanh nghiệp, giá điều chỉnh và chỗ lệch trong SQLite."""

    def save_symbol_actions(
        self,
        symbol: str,
        actions: Sequence[CorporateAction],
        derived: BarChanges | None = None,
    ) -> None:
        records = [action.model_dump(mode="json") for action in actions]
        rows = [[record[name] for name in _ACTION] for record in records]
        with transaction(self.connection) as connection:
            connection.execute("DELETE FROM corporate_actions WHERE symbol = ?", (symbol,))
            connection.executemany(_insert("corporate_actions", _ACTION), rows)
            if derived is None:
                return
            if not derived.history.empty:
                connection.executemany(
                    _insert("daily_bars_history", _HISTORY),
                    _rows(derived.history, _HISTORY, symbol=symbol),
                )
            for frame in (derived.inserted, derived.updated):
                if not frame.empty:
                    connection.executemany(_UPSERT_DAILY, _rows(frame, _DAILY, symbol=symbol))

    def load_actions(self, symbol: str) -> list[CorporateAction]:
        rows = self.connection.execute(
            f"SELECT {', '.join(_ACTION)} FROM corporate_actions "
            "WHERE symbol = ? ORDER BY ex_date, type, seq",
            (symbol,),
        )
        return [
            CorporateAction.model_validate({**dict(row), "verified": bool(row["verified"])})
            for row in rows
        ]

    def save_symbol_adjustment(
        self,
        symbol: str,
        adjusted: pd.DataFrame,
        mismatches: Sequence[AdjustmentMismatch],
    ) -> None:
        bars = _rows(adjusted, _ADJUSTED, symbol=symbol)
        records = [item.model_dump(mode="json") for item in mismatches]
        found = [[record[name] for name in _MISMATCH] for record in records]
        with transaction(self.connection) as connection:
            connection.execute("DELETE FROM adjusted_bars WHERE symbol = ?", (symbol,))
            connection.execute("DELETE FROM adjustment_mismatches WHERE symbol = ?", (symbol,))
            connection.executemany(_insert("adjusted_bars", _ADJUSTED), bars)
            connection.executemany(_insert("adjustment_mismatches", _MISMATCH), found)

    def load_adjusted_bars(self, symbol: str) -> pd.DataFrame:
        cursor = self.connection.execute(
            f"SELECT {', '.join(_ADJUSTED)} FROM adjusted_bars WHERE symbol = ? ORDER BY date",
            (symbol,),
        )
        frame = pd.DataFrame([tuple(row) for row in cursor], columns=list(_ADJUSTED))
        return _typed(frame)

    def load_mismatches(self, symbol: str) -> list[AdjustmentMismatch]:
        rows = self.connection.execute(
            f"SELECT {', '.join(_MISMATCH)} FROM adjustment_mismatches "
            "WHERE symbol = ? ORDER BY change_date, kind",
            (symbol,),
        )
        return [AdjustmentMismatch.model_validate(dict(row)) for row in rows]
