"""Chữ trợ giúp hai ngôn ngữ cho lệnh và tùy chọn (FR-018).

Tiếng Việt đứng trước, tiếng Anh theo sau sau dấu “EN:”, ví dụ
`bilingual("Chạy thử.", "Dry run.")` cho `Chạy thử. — EN: Dry run.`.
"""

ENGLISH_MARK = "EN:"


def bilingual(vietnamese: str, english: str) -> str:
    """Một chuỗi trợ giúp có cả tiếng Việt và tiếng Anh."""
    return f"{vietnamese} — {ENGLISH_MARK} {english}"
