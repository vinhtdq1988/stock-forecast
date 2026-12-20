"""Lõi không được dùng adapter, `cli`, `sqlite3` hay `httpx` (constitution, nguyên tắc VI)."""

import ast
from pathlib import Path

PACKAGE = Path(__file__).resolve().parents[2] / "src" / "stock_analysis"
CORE_PACKAGES = ("core", "indicators", "analyzers", "aggregators", "backtest")
FORBIDDEN = ("stock_analysis.adapters", "stock_analysis.cli", "sqlite3", "httpx")


def imported_modules(source: str, package: str) -> set[str]:
    """Tên đầy đủ của mọi thứ được import trong `source`, thuộc gói `package`."""
    found: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            parents = package.split(".")[: len(package.split(".")) - node.level + 1]
            base = ".".join([*(parents if node.level else []), node.module or ""]).strip(".")
            found.update(f"{base}.{alias.name}" for alias in node.names)
    return found


def violations(source: str, package: str) -> list[str]:
    return sorted(
        module
        for module in imported_modules(source, package)
        if any(module == name or module.startswith(f"{name}.") for name in FORBIDDEN)
    )


def test_core_packages_do_not_import_forbidden_modules() -> None:
    files = [path for name in CORE_PACKAGES for path in (PACKAGE / name).rglob("*.py")]
    found = {}
    for path in files:
        parts = path.relative_to(PACKAGE.parent).parent.parts
        if bad := violations(path.read_text(encoding="utf-8"), ".".join(parts)):
            found[path.relative_to(PACKAGE).as_posix()] = bad

    assert files, "không tìm thấy mã nguồn của lõi"
    assert found == {}


def test_the_check_catches_every_form_of_forbidden_import() -> None:
    sample = """
import sqlite3
import httpx._client
from stock_analysis import adapters, config
from stock_analysis.cli.app import app
from ..adapters.storage import raw_store
from .errors import ConfigError
"""

    assert violations(sample, "stock_analysis.core") == [
        "httpx._client",
        "sqlite3",
        "stock_analysis.adapters",
        "stock_analysis.adapters.storage.raw_store",
        "stock_analysis.cli.app.app",
    ]
