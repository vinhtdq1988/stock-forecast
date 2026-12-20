"""Tuyên bố miễn trừ song ngữ (`requirements.md` mục 1.4).

Mọi báo cáo, màn hình và kết quả `--json` có dự báo đều chèn qua ba hàm dưới đây.
"""

from collections.abc import Mapping
from typing import Any

VIETNAMESE = (
    "Kết quả của hệ thống là thông tin tham khảo dựa trên thống kê quá khứ, "
    "không phải khuyến nghị đầu tư và không đảm bảo lợi nhuận."
)
ENGLISH = (
    "The results of this system are reference information based on past statistics. "
    "This is not investment advice and it does not guarantee any profit."
)


def add_to_markdown(body: str) -> str:
    """Thêm khối trích dẫn ở cuối tài liệu Markdown."""
    return f"{body.rstrip(chr(10))}\n\n> {VIETNAMESE}\n>\n> {ENGLISH}\n"


def add_to_console(body: str) -> str:
    """Thêm hai dòng ở cuối phần in ra màn hình."""
    return f"{body.rstrip(chr(10))}\n\n{VIETNAMESE}\n{ENGLISH}\n"


def add_to_json(payload: Mapping[str, Any]) -> dict[str, Any]:
    """Trả bản sao có thêm trường `disclaimer`."""
    return {**payload, "disclaimer": {"vi": VIETNAMESE, "en": ENGLISH}}
