"""Plugin mẫu cho test, và cách gỡ chúng khỏi sổ đăng ký chung sau mỗi test."""

import shutil
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from stock_analysis.cli.composition import load_builtin_plugins
from stock_analysis.registry import default_registry

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "plugins"
# Tiền tố tên module của plugin trong `plugins/` và của module entry point giả trong test.
MODULE_PREFIXES = ("stock_analysis_plugins", "sa_test_plugin")


def copy_plugin(name: str, plugins_dir: Path) -> Path:
    """Chép `tests/fixtures/plugins/<name>.py` vào thư mục plugin."""
    plugins_dir.mkdir(parents=True, exist_ok=True)
    return Path(shutil.copy(FIXTURES / f"{name}.py", plugins_dir))


@contextmanager
def isolated_plugins() -> Iterator[None]:
    """Mọi plugin được đăng ký trong khối này bị gỡ khi ra khỏi khối."""
    load_builtin_plugins()
    registered = {(entry.kind, entry.id) for entry in default_registry.entries()}
    modules = set(sys.modules)
    try:
        yield
    finally:
        for entry in default_registry.entries():
            if (entry.kind, entry.id) not in registered:
                default_registry.unregister(entry.kind, entry.id)
        for name in set(sys.modules) - modules:
            if name.startswith(MODULE_PREFIXES):
                del sys.modules[name]
