"""Constitution IV: tắt một cảnh báo của công cụ phải kèm lý do ngay tại dòng đó.

Test quét `src/`, `scripts/`, `tests/`. Mọi chú thích `# noqa` và `# type: ignore` phải có lý do
cùng dòng, ví dụ `# noqa: DTZ001 - giờ Việt Nam` hoặc `# type: ignore[misc]  # lý do`.
"""

from __future__ import annotations

import io
import re
import tokenize
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCANNED = ("src", "scripts", "tests")

_DIRECTIVE = re.compile(
    r"""\#\s*(?:
        noqa(?:\s*:\s*[A-Z]+[0-9]+(?:\s*,\s*[A-Z]+[0-9]+)*)?
        |
        type\s*:\s*ignore(?:\[[^\]]*\])?
    )""",
    re.IGNORECASE | re.VERBOSE,
)
_SEPARATORS = " \t-–—#;:"
_MIN_REASON_LETTERS = 3


def missing_reasons(source: str) -> list[tuple[int, str]]:
    """Trả về `(số dòng, chú thích)` của mọi chỗ tắt cảnh báo mà không nêu lý do.

    Dùng `tokenize` nên chuỗi ký tự có chứa chữ `noqa` không bị tính nhầm.
    """
    found: list[tuple[int, str]] = []
    for token in tokenize.generate_tokens(io.StringIO(source).readline):
        if token.type != tokenize.COMMENT:
            continue
        match = _DIRECTIVE.search(token.string)
        if match is None:
            continue
        reason = token.string[match.end() :].strip(_SEPARATORS)
        letters = sum(char.isalpha() for char in reason)
        if letters < _MIN_REASON_LETTERS:
            found.append((token.start[0], token.string))
    return found


def _python_files() -> list[Path]:
    files: list[Path] = []
    for folder in SCANNED:
        files.extend(sorted((ROOT / folder).rglob("*.py")))
    return files


def test_checker_catches_violations() -> None:
    bad = (
        "x = 1  # noqa\ny = 2  # noqa: DTZ001\nz = 3  # type: ignore[misc]\nw = 4  # type: ignore\n"
    )
    assert [line for line, _ in missing_reasons(bad)] == [1, 2, 3, 4]


def test_checker_accepts_reasons() -> None:
    good = (
        "x = 1  # noqa: DTZ001 - giờ Việt Nam\n"
        "y = 2  # noqa: DTZ001, DTZ007 - chỉ lấy ngày\n"
        "z = 3  # type: ignore[misc]  # mypy không suy ra được kiểu của lambda\n"
        "w = 4  # type: ignore[arg-type] - cố ý truyền sai kiểu để thử lỗi\n"
    )
    assert missing_reasons(good) == []


def test_checker_ignores_text_inside_strings() -> None:
    assert missing_reasons('text = "# noqa"\n') == []


def test_every_suppression_has_a_reason() -> None:
    problems = [
        f"{path.relative_to(ROOT).as_posix()}:{line}: thiếu lý do: {comment}"
        for path in _python_files()
        for line, comment in missing_reasons(path.read_text(encoding="utf-8"))
    ]
    assert not problems, "\n".join(problems)
