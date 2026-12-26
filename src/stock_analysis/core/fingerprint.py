"""Dấu vân tay dữ liệu đầu vào của một phép tính (`data-model.md`, “Dấu vân tay dữ liệu”).

Gồm mọi dữ liệu phép tính được đọc: giá gốc, sự kiện doanh nghiệp và chỉ số, trong khoảng từ
`history_start` đến `as_of`. Không gồm `file_id` và `ingested_at`, nên dựng lại cơ sở dữ liệu từ
kho thô cho cùng mã băm.
"""

import hashlib
import json
from collections.abc import Collection
from dataclasses import asdict
from datetime import date
from typing import Any

import pandas as pd

from stock_analysis.core.extra_data import ExtraData, cut_extra
from stock_analysis.core.models import CorporateAction

_PRICES = ("open", "high", "low", "close", "volume")


def _in_range(table: pd.DataFrame, first: date, last: date) -> pd.DataFrame:
    return table[(table["date"] >= pd.Timestamp(first)) & (table["date"] <= pd.Timestamp(last))]


def _bar_rows(table: pd.DataFrame, columns: tuple[str, ...]) -> list[list[Any]]:
    """Các dòng đã sắp thứ tự; giá là số thực, khối lượng là số nguyên."""
    rows = []
    for record in table.to_dict("records"):
        rows.append(
            [
                record["date"].strftime("%Y-%m-%d")
                if name == "date"
                else _plain(name, record[name])
                for name in columns
            ]
        )
    return sorted(rows)


def _plain(name: str, value: Any) -> Any:
    if name == "volume":
        return int(value)
    if name == "derived":
        return bool(value)
    if name == "symbol":
        return str(value)
    return float(value)


def data_fingerprint(
    *,
    bars: pd.DataFrame,
    actions: Collection[CorporateAction],
    index_bars: pd.DataFrame,
    history_start: date,
    as_of: date,
    extra: ExtraData | None = None,
) -> str:
    """SHA-256 của JSON đã sắp thứ tự.

    `bars` là giá gốc có các cột `symbol`, `date`, bốn mức giá, `volume`, `derived` (của một
    hoặc nhiều mã). `index_bars` là chỉ số tham chiếu. Sự kiện lấy theo `ex_date`.

    `extra` chỉ được đưa vào khi một phương pháp đang bật có dùng dữ liệu bổ sung. Trống hoặc chưa
    có dòng nào thì mã giữ nguyên như trước khi có dữ liệu này.
    """
    data: dict[str, Any] = {
        "bars": _bar_rows(
            _in_range(bars, history_start, as_of), ("symbol", "date", *_PRICES, "derived")
        ),
        "index": _bar_rows(_in_range(index_bars, history_start, as_of), ("date", *_PRICES)),
        "actions": sorted(
            [
                action.symbol,
                action.ex_date.isoformat(),
                action.type,
                action.seq,
                action.ratio,
                action.amount,
                action.price,
                action.factor,
            ]
            for action in actions
            if history_start <= action.ex_date <= as_of
        ),
    }
    known = None if extra is None else cut_extra(extra, as_of)
    if known is not None and not known.is_empty:
        data["extra"] = json.loads(json.dumps(asdict(known), default=str))
    text = json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()
