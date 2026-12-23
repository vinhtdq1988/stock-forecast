"""`actions_hash`: mã băm các đầu vào quyết định danh sách sự kiện của một mã.

Dùng để biết người dùng đã sửa sự kiện mà chưa chạy lại `sa quality` và `sa adjust`
(`data-model.md`, mục `pipeline_runs`).
"""

import hashlib
import json
from collections.abc import Mapping, Sequence
from typing import Any

from stock_analysis.core.models import CorporateAction


def _canonical(value: Any) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=False, default=str)


def actions_hash(
    symbol: str,
    entries: Sequence[Mapping[str, Any]],
    *,
    settings: Mapping[str, Any],
    adjustment_version: str,
    external: Sequence[CorporateAction] | None = None,
) -> str:
    """SHA-256 của mục nhập tay và sự kiện nguồn ngoài của `symbol`, cấu hình và phiên bản.

    `settings` là nhóm `corporate_actions` của cấu hình; đường dẫn file không tính.
    Không có sự kiện nguồn ngoài của `symbol` thì mã băm giống hệt trước khi có nguồn ngoài.
    """
    own = sorted(
        _canonical({str(key): value for key, value in entry.items()})
        for entry in entries
        if str(entry.get("symbol") or "").strip().upper() == symbol
    )
    payload: dict[str, Any] = {
        "entries": own,
        "settings": {key: value for key, value in settings.items() if key != "file"},
        "adjustment": adjustment_version,
    }
    outside = sorted(
        _canonical(action.model_dump(mode="json"))
        for action in external or ()
        if action.symbol == symbol
    )
    if outside:
        payload["external"] = outside
    return hashlib.sha256(_canonical(payload).encode("utf-8")).hexdigest()
