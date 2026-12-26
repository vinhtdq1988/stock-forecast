"""File phủ: phần cấu hình riêng của một challenger, ghép lên cấu hình gốc.

Chỉ được thay cấu trúc mô hình. Nhãn, khung và dữ liệu phải giống champion thì hai mô hình mới so
được. Quy tắc ghép giống `config/loader.py`: từ điển ghép theo khóa, danh sách thay cả.
"""

from collections.abc import Mapping
from pathlib import Path
from typing import Any

from stock_analysis.config.loader import merge, read_yaml
from stock_analysis.config.schema import AppConfig, parse_config
from stock_analysis.core.errors import ConfigError

ALLOWED_SECTIONS = ("analyzers", "aggregator", "indicators", "learning")


def check_overlay(overlay: Mapping[str, Any]) -> None:
    """Có mục không được phép thì báo `ConfigError` nêu tên mục."""
    unknown = sorted(str(name) for name in overlay if name not in ALLOWED_SECTIONS)
    if unknown:
        raise ConfigError(
            f"File phủ không được thay mục: {', '.join(unknown)}. "
            f"Các mục được phép: {', '.join(ALLOWED_SECTIONS)}"
        )


def read_overlay(path: Path) -> dict[str, Any]:
    overlay = read_yaml(path)
    check_overlay(overlay)
    return overlay


def apply_overlay(config: AppConfig, overlay: Mapping[str, Any]) -> AppConfig:
    """Cấu hình gốc sau khi phủ, đã qua mọi kiểm tra của `AppConfig`."""
    check_overlay(overlay)
    return parse_config(merge(config.model_dump(mode="python"), overlay))
