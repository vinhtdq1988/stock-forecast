"""Sự kiện doanh nghiệp nhập tay từ `config/corporate_actions.yaml` (F1.05).

Một mục thiếu hoặc sai chỉ bị báo lại, không làm dừng chương trình. Chỉ khi cả file không đọc
được dưới dạng danh sách YAML thì mới là lỗi cấu hình.
"""

from collections.abc import Mapping, Sequence
from datetime import date
from pathlib import Path
from typing import Any

import yaml
from pydantic import ValidationError

from stock_analysis.core.errors import ConfigError
from stock_analysis.core.models import (
    MANUAL_SOURCE,
    ActionBatch,
    CorporateAction,
    RejectedEntry,
)

# Khóa người dùng được ghi. `note` chỉ để ghi chú.
_ALLOWED = {"symbol", "ex_date", "type", "ratio", "amount", "price", "source_ref", "note"}


class ManualCorporateActions:
    """Nguồn sự kiện doanh nghiệp do người dùng nhập trong `config/corporate_actions.yaml`."""

    id = "manual_corporate_actions"

    def __init__(self, path: Path) -> None:
        self.path = path

    def load(self, symbols: Sequence[str]) -> ActionBatch:
        wanted = set(symbols)
        actions: list[CorporateAction] = []
        rejected: list[RejectedEntry] = []
        entries: list[Mapping[str, Any]] = []
        counts: dict[tuple[str, date, str], int] = {}
        for number, entry in enumerate(self._read(), start=1):
            if not isinstance(entry, dict):
                rejected.append(RejectedEntry(reason=f"mục {number} không phải cặp khóa: giá trị"))
                continue
            symbol = str(entry.get("symbol") or "").strip().upper()
            if symbol and symbol not in wanted:
                continue
            entries.append(entry)
            day = entry.get("ex_date")
            day = day if type(day) is date else None
            try:
                action = _parse(entry, symbol, day)
            except ValueError as error:
                rejected.append(
                    RejectedEntry(
                        symbol=symbol or None,
                        ex_date=day,
                        reason=f"mục {number}: {_explain(error)}",
                    )
                )
                continue
            key = (action.symbol, action.ex_date, action.type)
            counts[key] = counts.get(key, 0) + 1
            actions.append(action.model_copy(update={"seq": counts[key]}))
        return ActionBatch(actions=tuple(actions), rejected=tuple(rejected), entries=tuple(entries))

    def _read(self) -> list[Any]:
        if not self.path.exists():
            return []
        try:
            data = yaml.safe_load(self.path.read_text(encoding="utf-8-sig"))
        # PyYAML báo ngày không tồn tại (2024-13-01) bằng `ValueError`.
        except (OSError, ValueError, yaml.YAMLError) as error:
            raise ConfigError(f"Không đọc được file sự kiện {self.path}: {error}") from error
        if data is None:
            return []
        if not isinstance(data, list):
            raise ConfigError(f"File sự kiện {self.path} phải là một danh sách")
        return data


def _parse(entry: Mapping[str, Any], symbol: str, day: date | None) -> CorporateAction:
    unknown = sorted(str(key) for key in set(entry) - _ALLOWED)
    if unknown:
        raise ValueError(f"khóa không dùng được: {', '.join(unknown)}")
    if not symbol:
        raise ValueError("thiếu symbol")
    if day is None:
        raise ValueError("ex_date phải là ngày dạng YYYY-MM-DD")
    reference = entry.get("source_ref")
    return CorporateAction.model_validate(
        {
            "symbol": symbol,
            "ex_date": day,
            "type": entry.get("type"),
            "ratio": entry.get("ratio"),
            "amount": entry.get("amount"),
            "price": entry.get("price"),
            "source": MANUAL_SOURCE,
            "source_ref": reference,
            "verified": bool(reference),
        }
    )


def _explain(error: ValueError) -> str:
    if not isinstance(error, ValidationError):
        return str(error)
    parts = []
    for detail in error.errors():
        where = ".".join(str(part) for part in detail["loc"])
        message = detail["msg"].removeprefix("Value error, ")
        parts.append(f"{where}: {message}" if where else message)
    return "; ".join(parts)
