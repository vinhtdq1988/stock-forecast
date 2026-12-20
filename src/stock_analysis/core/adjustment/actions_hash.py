"""`actions_hash`: mã băm các đầu vào quyết định danh sách sự kiện của một mã.

Dùng để biết người dùng đã sửa sự kiện mà chưa chạy lại `sa quality` và `sa adjust`
(`data-model.md`, mục `pipeline_runs`).
"""

import hashlib
import json
from collections.abc import Mapping, Sequence
from typing import Any


def _canonical(value: Any) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=False, default=str)


def actions_hash(
    symbol: str,
    entries: Sequence[Mapping[str, Any]],
    *,
    settings: Mapping[str, Any],
    adjustment_version: str,
) -> str:
    """SHA-256 của mục nhập tay của `symbol`, cấu hình sự kiện và phiên bản điều chỉnh.

    `settings` là nhóm `corporate_actions` của cấu hình; đường dẫn file không tính.
    """
    own = sorted(
        _canonical({str(key): value for key, value in entry.items()})
        for entry in entries
        if str(entry.get("symbol") or "").strip().upper() == symbol
    )
    payload = {
        "entries": own,
        "settings": {key: value for key, value in settings.items() if key != "file"},
        "adjustment": adjustment_version,
    }
    return hashlib.sha256(_canonical(payload).encode("utf-8")).hexdigest()
