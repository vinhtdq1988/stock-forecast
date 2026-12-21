"""Constitution IV: port và lớp công khai phải có docstring.

Lớp công khai là lớp có tên không bắt đầu bằng `_`. Mọi port trong `core/ports.py` cũng là lớp
nên bị kiểm theo cùng quy tắc.
"""

from __future__ import annotations

import ast
from pathlib import Path

PACKAGE = Path(__file__).resolve().parents[2] / "src" / "stock_analysis"
PORTS = PACKAGE / "core" / "ports.py"


def classes_without_docstring(source: str) -> list[tuple[int, str]]:
    """Trả về `(số dòng, tên lớp)` của mọi lớp công khai thiếu docstring."""
    tree = ast.parse(source)
    return [
        (node.lineno, node.name)
        for node in ast.walk(tree)
        if isinstance(node, ast.ClassDef)
        and not node.name.startswith("_")
        and not ast.get_docstring(node)
    ]


def test_checker_catches_missing_docstring() -> None:
    bad = (
        "class Open:\n    pass\n\n"
        "class Empty:\n    '''   '''\n\n"
        "class Outer:\n    '''Có.'''\n    class Inner:\n        pass\n"
    )
    assert classes_without_docstring(bad) == [(1, "Open"), (4, "Empty"), (9, "Inner")]


def test_checker_accepts_documented_and_private_classes() -> None:
    good = "class Open:\n    '''Có docstring.'''\n\nclass _Helper:\n    pass\n"
    assert classes_without_docstring(good) == []


def test_every_public_class_has_a_docstring() -> None:
    problems = [
        f"{path.relative_to(PACKAGE.parent).as_posix()}:{line}: lớp {name} thiếu docstring"
        for path in sorted(PACKAGE.rglob("*.py"))
        for line, name in classes_without_docstring(path.read_text(encoding="utf-8"))
    ]
    assert not problems, "\n".join(problems)


def test_every_port_has_a_docstring() -> None:
    assert PORTS.exists()
    problems = [
        f"core/ports.py:{line}: port {name} thiếu docstring"
        for line, name in classes_without_docstring(PORTS.read_text(encoding="utf-8"))
    ]
    assert not problems, "\n".join(problems)
