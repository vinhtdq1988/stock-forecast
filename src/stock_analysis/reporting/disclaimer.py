"""Tuyên bố miễn trừ song ngữ (`requirements.md` mục 1.4).

Mọi báo cáo, trang HTML, màn hình và kết quả `--json` có dự báo đều chèn qua các hàm dưới đây.
"""

import html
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


def add_to_html(page: str) -> str:
    """Thêm chân trang có hai câu, ngay trước `</body>` (không có thì ở cuối trang)."""
    footer = (
        '<footer class="disclaimer">'
        f'<p lang="vi">{html.escape(VIETNAMESE)}</p>'
        f'<p lang="en">{html.escape(ENGLISH)}</p>'
        "</footer>"
    )
    end = page.rfind("</body>")
    if end < 0:
        return f"{page}{footer}\n"
    return f"{page[:end]}{footer}{page[end:]}"


def add_to_json(payload: Mapping[str, Any]) -> dict[str, Any]:
    """Trả bản sao có thêm trường `disclaimer`."""
    return {**payload, "disclaimer": {"vi": VIETNAMESE, "en": ENGLISH}}
