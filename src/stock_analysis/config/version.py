"""Hai mã phiên bản: 12 ký tự đầu của SHA-256 trên JSON đã sắp khóa và bỏ bí mật.

- `config_version` tính từ toàn bộ cấu hình và nội dung file lịch, file sự kiện. Dùng để chạy
  lại đúng một lần chạy.
- `model_spec_version` chỉ tính phần ảnh hưởng tới dự báo. Dùng để gộp các dự báo cùng mô hình.
"""

import hashlib
import json
import re
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from stock_analysis.config.schema import AppConfig

VERSION_LENGTH = 12
# Khóa trông như bí mật bị bỏ khỏi bản chụp, kể cả trong `params` của plugin.
SECRET_KEY = re.compile(r"(token|secret|password|passwd|api_?key)", re.IGNORECASE)


def _without_secrets(value: Any) -> Any:
    if isinstance(value, dict):
        return {
            key: _without_secrets(item)
            for key, item in value.items()
            if not SECRET_KEY.search(str(key))
        }
    if isinstance(value, list | tuple):
        return [_without_secrets(item) for item in value]
    return value


def _digest(data: Any) -> str:
    text = json.dumps(data, sort_keys=True, ensure_ascii=False, separators=(",", ":"), default=str)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:VERSION_LENGTH]


def _dump(config: AppConfig) -> dict[str, Any]:
    data: dict[str, Any] = _without_secrets(config.model_dump(mode="json"))
    return data


def read_versioned_files(config: AppConfig, *, base_dir: Path = Path(".")) -> dict[str, str | None]:
    """Nội dung file lịch và file sự kiện nhập tay. File không có thì là `None`."""
    paths = {
        "calendar": config.market_rules.calendar_file,
        "corporate_actions": config.corporate_actions.file,
    }
    return {
        name: (base_dir / path).read_text(encoding="utf-8") if (base_dir / path).exists() else None
        for name, path in paths.items()
    }


def snapshot(config: AppConfig, files: Mapping[str, str | None]) -> dict[str, Any]:
    """Bản chụp để lưu vào `config_versions`."""
    return {**_dump(config), "files": dict(files)}


def config_version(config: AppConfig, files: Mapping[str, str | None]) -> str:
    """Mã của toàn bộ cấu hình cùng nội dung các file đi kèm."""
    return _digest(snapshot(config, files))


def model_spec_version(config: AppConfig, components: Sequence[str]) -> str:
    """Mã của mô hình.

    `components` là danh sách `id@version` của từng chỉ báo, phương pháp, cách tổng hợp, hàm
    nhãn, cách điều chỉnh giá và khung dự báo đang dùng.
    """
    data = _dump(config)
    inference = dict(data["corporate_actions"])
    del inference["file"]
    spec = {
        "analysis": data["analysis"],
        "indicators": data["indicators"],
        "analyzers": sorted(
            (item for item in data["analyzers"] if item["enabled"]), key=lambda item: item["id"]
        ),
        "aggregator": data["aggregator"],
        "labels": data["labels"],
        "min_history_sessions": data["quality"]["min_history_sessions"],
        "data_source": data["data_source"]["primary"],
        "corporate_actions": inference,
        "components": sorted(components),
    }
    if config.learning.enabled:
        # Tắt thì mã giống hệt trước khi có tự học. Số phiên nhắc duyệt không ảnh hưởng dự báo.
        learning = dict(data["learning"])
        del learning["approval_reminder_sessions"]
        spec["learning"] = learning
    return _digest(spec)
