"""Đọc và kiểm `config/trading_rules_vn.yaml`.

Mỗi quy tắc của mỗi sàn là một danh sách dòng nối tiếp nhau theo ngày. Dòng sai được nêu theo vị
trí, ví dụ `lot_size.HOSE.1` là dòng thứ hai của lô giao dịch ở HOSE.
"""

import hashlib
import json
from collections.abc import Mapping
from dataclasses import asdict
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from stock_analysis.config.loader import read_yaml
from stock_analysis.core.errors import ConfigError, ConfigIssue
from stock_analysis.core.trading_rules import RULE_NAMES, RuleName, RulePeriod, TradingRules

# Chỗ giữ cho văn bản nguồn chưa biết; dòng còn chữ này không được đánh dấu đã đối chiếu.
MISSING_SOURCE = "cần chủ dự án bổ sung"
_REQUIRED = {"from", "to", "value", "source", "verified"}
_OPTIONAL = {"note"}


def _is_number(value: Any) -> bool:
    return isinstance(value, int | float) and not isinstance(value, bool)


def _ticks(value: Any) -> tuple[tuple[float, float], ...]:
    rows = value if isinstance(value, list) else []
    good = rows and all(
        isinstance(row, list) and len(row) == 2 and all(_is_number(item) for item in row)
        for row in rows
    )
    if not good:
        raise ValueError("bước giá phải là danh sách cặp [giá từ, bước]")
    found = tuple((float(start), float(step)) for start, step in rows)
    starts = [start for start, _ in found]
    if starts[0] != 0 or starts != sorted(set(starts)) or min(step for _, step in found) <= 0:
        raise ValueError("bước giá phải bắt đầu từ 0, tăng dần và có bước lớn hơn 0")
    return found


def _value(rule: RuleName, value: Any) -> Any:
    if rule == "tick_size":
        return _ticks(value)
    if not _is_number(value):
        raise ValueError("value phải là số")
    if rule in ("lot_size", "settlement"):
        if not isinstance(value, int) or value < 1:
            raise ValueError("value phải là số nguyên từ 1 trở lên")
        return value
    if not 0 <= value < 1 or (rule == "price_band" and value == 0):
        raise ValueError("value phải là tỷ lệ nằm trong khoảng từ 0 đến 1")
    return float(value)


def _period(rule: RuleName, exchange: str, row: Any) -> RulePeriod:
    if not isinstance(row, Mapping):
        raise ValueError("phải gồm các cặp khóa: giá trị")
    unknown = sorted(str(key) for key in set(row) - _REQUIRED - _OPTIONAL)
    if unknown:
        raise ValueError(f"khóa lạ: {', '.join(unknown)}")
    missing = sorted(_REQUIRED - set(row))
    if missing:
        raise ValueError(f"thiếu {', '.join(missing)}")
    start, end, source, verified = row["from"], row["to"], row["source"], row["verified"]
    if type(start) is not date or not (end is None or type(end) is date):
        raise ValueError("from và to phải là ngày; to có thể để null")
    if end is not None and end < start:
        raise ValueError("to phải không trước from")
    if not isinstance(source, str) or not source.strip():
        raise ValueError("thiếu văn bản nguồn (source)")
    if not isinstance(verified, bool):
        raise ValueError("verified phải là true hoặc false")
    if verified and MISSING_SOURCE in source:
        raise ValueError("chưa có văn bản nguồn nên không được đặt verified: true")
    return RulePeriod(rule, exchange, start, end, _value(rule, row["value"]), source, verified)


def _gap(previous: RulePeriod, current: RulePeriod) -> str | None:
    if previous.end is None or current.start <= previous.end:
        return "chồng ngày với dòng trước"
    if current.start != previous.end + timedelta(days=1):
        return "hở ngày so với dòng trước"
    return None


def parse_trading_rules(data: Mapping[str, Any]) -> TradingRules:
    """Kiểm bảng đã đọc. Sai thì báo `ConfigError` nêu từng dòng sai."""
    issues = [ConfigIssue(str(key), "khóa lạ") for key in data if key not in RULE_NAMES]
    periods: list[RulePeriod] = []
    for rule in RULE_NAMES:
        exchanges = data.get(rule)
        if not isinstance(exchanges, Mapping) or not exchanges:
            issues.append(ConfigIssue(rule, "thiếu quy tắc này"))
            continue
        for exchange, rows in exchanges.items():
            if not isinstance(rows, list) or not rows:
                issues.append(ConfigIssue(f"{rule}.{exchange}", "phải có ít nhất một dòng"))
                continue
            previous: RulePeriod | None = None
            for position, row in enumerate(rows):
                try:
                    current = _period(rule, str(exchange), row)
                    problem = None if previous is None else _gap(previous, current)
                    if problem:
                        raise ValueError(problem)
                except ValueError as error:
                    issues.append(ConfigIssue(f"{rule}.{exchange}.{position}", str(error)))
                    # Dòng sau không so được với một dòng hỏng.
                    previous = None
                    continue
                periods.append(current)
                previous = current
    if issues:
        raise ConfigError("Bảng quy tắc thị trường không hợp lệ:", issues)
    return TradingRules(tuple(periods))


def load_trading_rules(path: Path) -> TradingRules:
    """Đọc và kiểm một file."""
    return parse_trading_rules(read_yaml(path))


def rules_hash(rules: TradingRules) -> str:
    """Mã băm nội dung bảng, để lưu cùng mỗi lần mô phỏng."""
    text = json.dumps([asdict(item) for item in rules.periods], default=str, sort_keys=True)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()
