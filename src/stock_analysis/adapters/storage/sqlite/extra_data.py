"""Dữ liệu bổ sung trên SQLite. Chỉ ghi thêm: dòng đã có khóa thì giữ giá trị đầu tiên."""

from collections.abc import Sequence
from datetime import date, datetime

from stock_analysis.adapters.storage.sqlite.connection import SqliteDatabase, transaction
from stock_analysis.core.extra_data import (
    BreadthDay,
    ExtraBatch,
    ExtraData,
    FlowDay,
    QuarterReport,
)

Row = tuple[object, ...]
# Cột khóa của từng bảng, luôn đứng đầu dòng.
_KEYS = {
    "flow_daily": ("symbol", "date"),
    "market_breadth_daily": ("date",),
    "fundamentals_quarterly": ("symbol", "quarter", "report_date"),
}


class SqliteExtraData(SqliteDatabase):
    """Đọc và ghi ba bảng `flow_daily`, `market_breadth_daily`, `fundamentals_quarterly`."""

    def save_extra_data(self, batch: ExtraBatch, *, source: str, at: datetime) -> int:
        if any(item.report_date is None for item in batch.reports):
            raise ValueError("Số liệu quý không có ngày công bố thì không được lưu")
        origin = (source, at.isoformat())
        rows: dict[str, list[Row]] = {
            "flow_daily": [
                (
                    item.symbol,
                    item.day.isoformat(),
                    item.foreign_net,
                    item.proprietary_net,
                    item.put_through,
                    *origin,
                )
                for item in batch.flows
            ],
            "market_breadth_daily": [
                (item.day.isoformat(), item.advancing, item.declining, item.unchanged, *origin)
                for item in batch.breadth
            ],
            "fundamentals_quarterly": [
                (
                    item.symbol,
                    item.quarter,
                    item.report_date.isoformat() if item.report_date else None,
                    item.net_profit,
                    item.equity,
                    *origin,
                )
                for item in batch.reports
            ],
        }
        with transaction(self.connection):
            return sum(self._add(table, found) for table, found in rows.items())

    def _add(self, table: str, rows: Sequence[Row]) -> int:
        """Thêm các dòng chưa có khóa; trả số dòng đã thêm."""
        keys = _KEYS[table]
        where = " AND ".join(f"{name} = ?" for name in keys)
        added = 0
        for row in rows:
            known = self.connection.execute(
                f"SELECT 1 FROM {table} WHERE {where}", row[: len(keys)]
            ).fetchone()
            if known is None:
                marks = ", ".join("?" * len(row))
                self.connection.execute(f"INSERT INTO {table} VALUES ({marks})", row)
                added += 1
        return added

    def load_extra_data(self, symbol: str) -> ExtraData:
        flows = self.connection.execute(
            "SELECT * FROM flow_daily WHERE symbol = ? ORDER BY date", (symbol,)
        )
        breadth = self.connection.execute("SELECT * FROM market_breadth_daily ORDER BY date")
        reports = self.connection.execute(
            "SELECT * FROM fundamentals_quarterly WHERE symbol = ? ORDER BY quarter, report_date",
            (symbol,),
        )
        return ExtraData(
            flows=tuple(
                FlowDay(
                    row["symbol"],
                    date.fromisoformat(row["date"]),
                    row["foreign_net"],
                    row["proprietary_net"],
                    row["put_through"],
                )
                for row in flows
            ),
            breadth=tuple(
                BreadthDay(
                    date.fromisoformat(row["date"]),
                    row["advancing"],
                    row["declining"],
                    row["unchanged"],
                )
                for row in breadth
            ),
            reports=tuple(
                QuarterReport(
                    row["symbol"],
                    row["quarter"],
                    date.fromisoformat(row["report_date"]),
                    row["net_profit"],
                    row["equity"],
                )
                for row in reports
            ),
        )
