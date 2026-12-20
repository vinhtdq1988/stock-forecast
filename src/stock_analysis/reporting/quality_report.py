"""Báo cáo chất lượng dữ liệu dạng Markdown (F3.02)."""

from collections import Counter
from collections.abc import Mapping, Sequence
from datetime import date, datetime
from pathlib import Path
from typing import get_args

from stock_analysis.core.models import QualityIssue, QualityRule
from stock_analysis.reporting import disclaimer

SINGLE_SOURCE_NOTE = "Lưu ý: dữ liệu chưa đối chiếu với nguồn độc lập."


def table(header: Sequence[str], rows: Sequence[Sequence[object]]) -> str:
    """Bảng Markdown; ô trống ghi `-`."""

    def line(cells: Sequence[object]) -> str:
        texts = ("-" if c is None else str(c).replace("|", "\\|") for c in cells)
        return f"| {' | '.join(texts)} |"

    return "\n".join([line(header), line(["---"] * len(header)), *(line(row) for row in rows)])


def section(title: str, lines: Sequence[str]) -> str:
    """Một mục của báo cáo; không có nội dung thì ghi “Không có”."""
    return f"## {title}\n\n" + ("\n".join(lines) if lines else "Không có.")


def write_markdown(path: Path, parts: Sequence[str]) -> None:
    """Ghi các phần của báo cáo kèm tuyên bố miễn trừ."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(disclaimer.add_to_markdown("\n\n".join(parts)), encoding="utf-8")


def write_quality_report(
    path: Path,
    *,
    run_id: str,
    created_at: datetime,
    latest_session: date,
    date_from: date | None,
    date_to: date | None,
    symbols: Sequence[str],
    issues: Sequence[QualityIssue],
    skipped: Mapping[str, Sequence[str]],
    errors: Mapping[str, str],
    warnings: Sequence[str],
) -> None:
    """Ghi báo cáo của **một** lần chạy; `issues` là các vấn đề của lần chạy đó."""
    names = [*symbols, *sorted({i.symbol for i in issues} - set(symbols))]
    counts = Counter((i.rule, i.symbol) for i in issues)
    summary = table(
        ["Quy tắc", *names],
        [[rule, *(counts[rule, name] for name in names)] for rule in get_args(QualityRule)],
    )
    head = [
        "# Báo cáo chất lượng dữ liệu",
        "\n".join(
            [
                f"- Lần chạy: `{run_id}`",
                f"- Thời điểm: {created_at:%Y-%m-%d %H:%M}",
                f"- Phiên gần nhất theo lịch: {latest_session}",
                f"- Khoảng ngày xét: {date_from or 'từ đầu'} đến {date_to or 'mới nhất'}",
            ]
        ),
        SINGLE_SOURCE_NOTE,
        section("Số vấn đề theo quy tắc và mã", [summary]),
        section(
            "Mã bị bỏ qua khi phân tích",
            [f"- {symbol}: {'; '.join(reasons)}" for symbol, reasons in skipped.items()],
        ),
        section("Mã bị lỗi khi kiểm tra", [f"- {s}: {error}" for s, error in errors.items()]),
        section("Cảnh báo về sự kiện doanh nghiệp", [f"- {warning}" for warning in warnings]),
    ]
    details = []
    for rule in get_args(QualityRule):
        found = [i for i in issues if i.rule == rule]
        if not found:
            continue
        rows = [[i.symbol, i.date, i.value, i.message] for i in found]
        body = table(["Mã", "Ngày", "Giá trị", "Chi tiết"], rows)
        details.append(section(f"{rule} ({found[0].severity})", [body]))
    write_markdown(path, [*head, *details])
