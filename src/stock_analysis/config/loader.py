"""Đọc và hợp nhất cấu hình.

Thứ tự ưu tiên, sau ghi đè trước: `config/default.yaml` → file của `--config` hoặc
`config/local.yaml` → biến môi trường `SA_…` → tham số dòng lệnh.

Biến môi trường dùng hai dấu gạch dưới để xuống một cấp, ví dụ `SA_LOGGING__LEVEL=DEBUG`
ghi đè `logging.level`. Giá trị được đọc như YAML. Từ điển được hợp nhất theo khóa; danh
sách và giá trị đơn bị thay cả.
"""

import os
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import yaml

from stock_analysis.config.schema import AppConfig, parse_config
from stock_analysis.core.errors import ConfigError, ConfigIssue

ENV_PREFIX = "SA_"
ENV_SEPARATOR = "__"
DEFAULT_FILE = Path("config") / "default.yaml"
LOCAL_FILE = Path("config") / "local.yaml"


def read_yaml(path: Path) -> dict[str, Any]:
    """Đọc một file YAML có gốc là từ điển. File trống cho từ điển rỗng."""
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8-sig"))
    except FileNotFoundError as error:
        raise ConfigError(f"Không thấy file cấu hình: {path}") from error
    except (OSError, UnicodeDecodeError, yaml.YAMLError) as error:
        raise ConfigError(f"Không đọc được file cấu hình {path}: {error}") from error
    if data is None:
        return {}
    if not isinstance(data, dict):
        raise ConfigError(f"File cấu hình {path} phải gồm các cặp khóa: giá trị")
    return data


def merge(base: Mapping[str, Any], override: Mapping[str, Any]) -> dict[str, Any]:
    """Hợp nhất hai từ điển; `override` thắng."""
    result = dict(base)
    for key, value in override.items():
        current = result.get(key)
        if isinstance(current, dict) and isinstance(value, dict):
            result[key] = merge(current, value)
        else:
            result[key] = value
    return result


def env_overrides(env: Mapping[str, str], base: Mapping[str, Any]) -> dict[str, Any]:
    """Đổi các biến `SA_…` thành từ điển lồng nhau.

    Tên khóa được so với `base` không phân biệt hoa thường (`HOSE`), vì Windows đổi tên
    biến môi trường thành chữ hoa.
    """
    result: dict[str, Any] = {}
    for name in sorted(env):
        if not name.upper().startswith(ENV_PREFIX):
            continue
        parts = name[len(ENV_PREFIX) :].split(ENV_SEPARATOR)
        try:
            value = yaml.safe_load(env[name])
        except yaml.YAMLError as error:
            raise ConfigError(
                "Biến môi trường không hợp lệ:", [ConfigIssue(name, str(error))]
            ) from error
        target = result
        current: Any = base
        for position, part in enumerate(parts):
            known = current if isinstance(current, Mapping) else {}
            key = next((k for k in known if str(k).lower() == part.lower()), part.lower())
            current = known.get(key)
            if position == len(parts) - 1:
                target[key] = value
            else:
                target = target.setdefault(key, {})
    return result


def load_config(
    config_path: Path | None = None,
    *,
    base_dir: Path = Path("."),
    env: Mapping[str, str] | None = None,
    overrides: Mapping[str, Any] | None = None,
) -> AppConfig:
    """Nạp cấu hình từ thư mục dự án `base_dir`.

    `config_path` là file của `--config`; không có thì dùng `config/local.yaml` nếu tồn tại.
    `overrides` là giá trị từ tham số dòng lệnh.
    """
    data = read_yaml(base_dir / DEFAULT_FILE)
    if config_path is not None:
        data = merge(data, read_yaml(config_path))
    elif (base_dir / LOCAL_FILE).exists():
        data = merge(data, read_yaml(base_dir / LOCAL_FILE))
    data = merge(data, env_overrides(os.environ if env is None else env, data))
    if overrides:
        data = merge(data, overrides)
    return parse_config(data)
