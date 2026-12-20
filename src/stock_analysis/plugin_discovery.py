"""Tìm plugin ngoài gói: module trong `plugins/` và entry point `stock_analysis.<loại>` (F0.04).

Nạp module là đủ, vì module tự đăng ký plugin của nó bằng các decorator trong `registry.py`.
Phần này ghi lại mỗi plugin đến từ đâu, và báo lỗi cấu hình khi trùng `id` hoặc khi một plugin
không nạp được. Gọi nhiều lần cũng chỉ đăng ký một lần.

Trong `plugins/`, mỗi file `.py` và mỗi thư mục có `__init__.py` là một plugin; tên bắt đầu
bằng `_` hoặc `.` bị bỏ qua. File trong một gói được import nhau bằng đường dẫn tương đối.
"""

import functools
import hashlib
import importlib.util
import re
import sys
from collections.abc import Callable, Iterable, Iterator
from importlib import metadata
from pathlib import Path
from typing import get_args

from stock_analysis.core.errors import ConfigError
from stock_analysis.registry import Kind, default_registry

ENTRY_POINT_PREFIX = "stock_analysis."
_MODULE_PREFIX = "stock_analysis_plugins"


def discover_plugins(
    plugins_dir: Path, *, entry_points: Iterable[metadata.EntryPoint] | None = None
) -> None:
    """Nạp mọi plugin ngoài. `entry_points` mặc định là các entry point đã cài trên máy."""
    for path in _plugin_paths(plugins_dir):
        _load(path.as_posix(), functools.partial(_import_path, path))
    for point in _installed_entry_points() if entry_points is None else entry_points:
        _load(f"entry point {point.group}:{point.name}", point.load)


def _plugin_paths(plugins_dir: Path) -> Iterator[Path]:
    if not plugins_dir.is_dir():
        return
    for path in sorted(plugins_dir.iterdir()):
        if path.name.startswith(("_", ".")):
            continue
        is_module = path.is_file() and path.suffix == ".py"
        if is_module or (path / "__init__.py").is_file():
            yield path


def _installed_entry_points() -> list[metadata.EntryPoint]:
    found: list[metadata.EntryPoint] = []
    for kind in get_args(Kind):
        group = f"{ENTRY_POINT_PREFIX}{kind}"
        found += sorted(metadata.entry_points(group=group), key=lambda point: point.name)
    return found


def _import_path(path: Path) -> None:
    """Import một file hoặc gói nằm ngoài `sys.path`, dưới một tên riêng theo đường dẫn."""
    digest = hashlib.sha256(str(path.resolve()).encode("utf-8")).hexdigest()[:10]
    name = f"{_MODULE_PREFIX}_{digest}_{re.sub(r'\W', '_', path.stem)}"
    if name in sys.modules:
        return
    is_package = path.is_dir()
    spec = importlib.util.spec_from_file_location(
        name,
        path / "__init__.py" if is_package else path,
        submodule_search_locations=[str(path)] if is_package else None,
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    try:
        spec.loader.exec_module(module)
    except BaseException:
        for loaded in [key for key in sys.modules if key == name or key.startswith(f"{name}.")]:
            del sys.modules[loaded]
        raise


def _load(source: str, load: Callable[[], object]) -> None:
    """Chạy `load`, rồi ghi `source` làm nguồn của những plugin nó vừa đăng ký."""
    before = {(entry.kind, entry.id) for entry in default_registry.entries()}
    failure: Exception | None = None
    try:
        load()
    except Exception as error:  # code bên ngoài: lỗi nào cũng phải nêu đúng plugin
        failure = error
    added = [e for e in default_registry.entries() if (e.kind, e.id) not in before]
    for entry in added:
        default_registry.unregister(entry.kind, entry.id)
    if failure is not None:
        # Đăng ký dở dang đã được gỡ ở trên.
        reason = str(failure)
        if not isinstance(failure, ConfigError):
            reason = f"{type(failure).__name__}: {reason}"
        raise ConfigError(f"Không nạp được plugin {source}: {reason}") from failure
    for entry in added:
        default_registry.register(entry.kind, entry.id, entry.factory, origin=source)
