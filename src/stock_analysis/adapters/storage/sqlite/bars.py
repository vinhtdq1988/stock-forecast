"""Cài `BarRepository` trên SQLite."""

import sqlite3
from collections.abc import Sequence
from typing import Any

import pandas as pd

from stock_analysis.adapters.storage.sqlite.connection import SqliteDatabase, transaction
from stock_analysis.core.bar_merge import BarChanges, UpsertCount
from stock_analysis.core.models import Instrument, RawFile

_PRICES = ("open", "high", "low", "close", "volume")
_DAILY = ("symbol", "date", *_PRICES, "derived", "file_id", "ingested_at")
_HISTORY = (*_DAILY, "replaced_at", "replaced_by_file_id", "reason")
_ADJUSTED = ("symbol", "date", "source", *_PRICES, "file_id")
_INDEX = ("index_code", "date", *_PRICES, "file_id")
_INSTRUMENT = (
    "symbol",
    "exchange",
    "name",
    "sector",
    "is_vn30",
    "suspended_from",
    "status",
)
_RAW_FILE = (
    "file_id",
    "source",
    "dataset",
    "file_date",
    "sha256",
    "path",
    "size_bytes",
    "fetched_at",
    "origin",
)


def _insert(table: str, columns: Sequence[str]) -> str:
    """Câu INSERT cho các cột cố định ở trên; tên không lấy từ dữ liệu vào."""
    return f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({', '.join('?' * len(columns))})"


def _upsert(table: str, columns: Sequence[str], key: Sequence[str]) -> str:
    updates = ", ".join(f"{c} = excluded.{c}" for c in columns if c not in key)
    return f"{_insert(table, columns)} ON CONFLICT ({', '.join(key)}) DO UPDATE SET {updates}"


_UPSERT_DAILY = _upsert("daily_bars", _DAILY, ("symbol", "date"))
# Bảng này luôn phản ánh file mới nhất: file cũ nạp sau không được ghi đè.
_UPSERT_ADJUSTED = (
    _upsert("source_adjusted_bars", _ADJUSTED, ("symbol", "date", "source"))
    + " WHERE (SELECT file_date FROM raw_files WHERE file_id = excluded.file_id)"
    + " >= (SELECT file_date FROM raw_files WHERE file_id = source_adjusted_bars.file_id)"
)


def _plain(column: str, value: Any) -> Any:
    """Đổi giá trị pandas, numpy thành kiểu SQLite hiểu được."""
    if column == "date":
        return value.strftime("%Y-%m-%d")
    if column in ("ingested_at", "replaced_at"):
        return value.isoformat()
    if column in ("volume", "derived"):
        return int(value)
    if column in ("open", "high", "low", "close"):
        return float(value)
    return value


def _rows(frame: pd.DataFrame, columns: Sequence[str], **constants: Any) -> list[list[Any]]:
    data = {
        name: [constants[name]] * len(frame) if name in constants else list(frame[name])
        for name in columns
    }
    return [
        [_plain(name, value) for name, value in zip(columns, row, strict=True)]
        for row in zip(*data.values(), strict=True)
    ]


def _typed(frame: pd.DataFrame) -> pd.DataFrame:
    """Trả kiểu dữ liệu của bảng giá chuẩn cho kết quả đọc từ SQLite."""
    frame["date"] = pd.to_datetime(frame["date"], format="%Y-%m-%d")
    for column in ("open", "high", "low", "close"):
        frame[column] = frame[column].astype("float64")
    frame["volume"] = frame["volume"].astype("int64")
    return frame


class SqliteBars(SqliteDatabase):
    """Lưu giá gốc, giá điều chỉnh của nguồn và chỉ số trong SQLite, mỗi mã một transaction."""

    def save_instruments(self, instruments: Sequence[Instrument]) -> None:
        rows = [
            [{**item.model_dump(mode="json"), "status": item.status}[name] for name in _INSTRUMENT]
            for item in instruments
        ]
        with transaction(self.connection) as connection:
            connection.executemany(_upsert("instruments", _INSTRUMENT, ("symbol",)), rows)

    def load_instruments(self) -> list[Instrument]:
        rows = self.connection.execute("SELECT * FROM instruments ORDER BY symbol")
        records = [dict(row) for row in rows]
        for record in records:
            del record["status"]  # suy ra từ `suspended_from`
        return [Instrument.model_validate(record) for record in records]

    def save_raw_file(self, file: RawFile) -> None:
        values = file.model_dump(mode="json")
        self.connection.execute(
            f"{_insert('raw_files', _RAW_FILE)} ON CONFLICT DO NOTHING",
            [values[name] for name in _RAW_FILE],
        )

    def load_raw_files(self) -> list[RawFile]:
        rows = self.connection.execute("SELECT * FROM raw_files ORDER BY fetched_at, file_id")
        return [RawFile.model_validate(dict(row)) for row in rows]

    def load_bars(self, symbol: str) -> pd.DataFrame:
        frame = _typed(self._read("daily_bars", _DAILY, "symbol = ?", (symbol,)))
        frame["derived"] = frame["derived"].astype(bool)
        frame["ingested_at"] = pd.to_datetime(frame["ingested_at"], format="ISO8601", utc=True)
        frame["source"] = frame["file_id"].str.split(":").str[0]
        return frame

    def save_symbol_prices(
        self, symbol: str, changes: BarChanges, adjusted: pd.DataFrame | None
    ) -> None:
        with transaction(self.connection) as connection:
            if not changes.history.empty:
                connection.executemany(
                    _insert("daily_bars_history", _HISTORY),
                    _rows(changes.history, _HISTORY, symbol=symbol),
                )
            for frame in (changes.inserted, changes.updated):
                if not frame.empty:
                    connection.executemany(_UPSERT_DAILY, _rows(frame, _DAILY, symbol=symbol))
            if adjusted is not None and not adjusted.empty:
                connection.executemany(_UPSERT_ADJUSTED, _rows(adjusted, _ADJUSTED, symbol=symbol))

    def load_bar_history(self, symbol: str) -> pd.DataFrame:
        query = (
            f"SELECT {', '.join(_HISTORY)} FROM daily_bars_history "
            "WHERE symbol = ? ORDER BY history_id"
        )
        return pd.read_sql_query(query, self.connection, params=(symbol,))

    def load_source_adjusted(self, symbol: str, source: str) -> pd.DataFrame:
        where = "symbol = ? AND source = ?"
        return _typed(self._read("source_adjusted_bars", _ADJUSTED, where, (symbol, source)))

    def save_index_bars(self, code: str, bars: pd.DataFrame) -> UpsertCount:
        rows = _rows(bars, _INDEX, index_code=code)
        with transaction(self.connection) as connection:
            stored = {
                row["date"]: tuple(row[c] for c in _PRICES)
                for row in connection.execute(
                    "SELECT * FROM index_bars WHERE index_code = ?", (code,)
                )
            }
            new = [row for row in rows if row[1] not in stored]
            changed = [
                row for row in rows if row[1] in stored and tuple(row[2:-1]) != stored[row[1]]
            ]
            connection.executemany(
                _upsert("index_bars", _INDEX, ("index_code", "date")), [*new, *changed]
            )
        return UpsertCount(len(new), len(changed), len(rows) - len(new) - len(changed))

    def load_index_bars(self, code: str) -> pd.DataFrame:
        return _typed(self._read("index_bars", _INDEX, "index_code = ?", (code,)))

    def _read(
        self, table: str, columns: Sequence[str], where: str, params: tuple[str, ...]
    ) -> pd.DataFrame:
        query = f"SELECT {', '.join(columns)} FROM {table} WHERE {where} ORDER BY date"
        cursor: sqlite3.Cursor = self.connection.execute(query, params)
        return pd.DataFrame([tuple(row) for row in cursor], columns=list(columns))
