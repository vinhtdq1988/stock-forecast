"""Báo cáo đối chiếu giữa các nguồn dạng Markdown (FR-023): `reports/reconcile/<run_id>.md`."""

from collections.abc import Mapping, Sequence
from datetime import date
from pathlib import Path

from stock_analysis.core.models import ReconcileResult
from stock_analysis.reporting import disclaimer
from stock_analysis.reporting.quality_report import section, table

_VERDICT_NOTE = {
    "PASS": "hai nguồn khớp nhau trong các ngưỡng",
    "FAIL": "hai nguồn lệch nhau quá ngưỡng (chưa biết nguồn nào sai)",
    "NO_DATA": "không có ngày chung để so",
}


def _day(value: date | None) -> str:
    return "-" if value is None else f"{value:%d/%m/%Y}"


def _percent(value: float) -> str:
    return f"{value:.1%}".replace(".", ",")


def _number(value: float) -> str:
    return f"{value:g}"


def _one(result: ReconcileResult) -> str:
    a, b = result.source_a, result.source_b
    lines = [
        f"Kết luận: **{result.verdict}** ({_VERDICT_NOTE[result.verdict]}).",
        "",
        table(
            ["Mục", "Giá trị"],
            [
                ["Khoảng so", f"{_day(result.date_from)} đến {_day(result.date_to)}"],
                ["Số phiên trong khoảng", result.sessions],
                ["Số ngày so được", result.compared],
                [f"Chỉ có ở {a}", result.only_a],
                [f"Chỉ có ở {b}", result.only_b],
                ["Số ngày lệch giá đóng cửa", result.close_mismatch],
                ["Số ngày lệch khối lượng", result.volume_mismatch],
                ["Tỷ lệ ngày thiếu", _percent(result.missing_rate)],
                ["Tỷ lệ ngày lệch", _percent(result.mismatch_rate)],
                [
                    f"Tỷ số trung vị giá {a} / {b}",
                    "-" if result.median_ratio is None else _number(result.median_ratio),
                ],
            ],
        ),
    ]
    if result.verdict == "NO_DATA":
        lines += ["", "Hai nguồn không có ngày chung nên không so được."]
    if result.worst:
        rows = [
            [
                _day(row.day),
                _number(row.close_a),
                _number(row.close_b),
                _percent(row.close_rel_diff),
                _number(row.volume_a),
                _number(row.volume_b),
                _percent(row.volume_rel_diff),
            ]
            for row in result.worst
        ]
        header = ["Ngày", f"Giá {a}", f"Giá {b}", "Lệch giá", f"KL {a}", f"KL {b}", "Lệch KL"]
        lines += ["", f"{len(result.worst)} ngày lệch lớn nhất:", "", table(header, rows)]
    used = ", ".join(f"{name} = {_number(value)}" for name, value in result.thresholds.items())
    lines += ["", f"Ngưỡng đã dùng: {used or 'không có'}."]
    return "\n".join(lines)


def render_reconcile_report(
    results: Sequence[ReconcileResult],
    *,
    run_id: str,
    errors: Mapping[str, str] | None = None,
) -> str:
    """Nội dung báo cáo của một lần chạy, kèm tuyên bố miễn trừ.

    `errors` là lỗi theo mã hoặc theo nguồn; các lỗi này không làm hỏng kết quả của mã khác.
    """
    parts = [
        f"# Đối chiếu giữa các nguồn dữ liệu\n\nLần chạy: `{run_id}`",
        "So giá đóng cửa gốc và khối lượng; không so giá điều chỉnh. Ngày chỉ có ở một nguồn nhưng "
        "nằm ngoài khoảng dữ liệu của nguồn kia không tính là thiếu.",
    ]
    for result in results:
        parts.append(
            section(f"{result.symbol}: {result.source_a} so với {result.source_b}", [_one(result)])
        )
    if not results:
        parts.append(section("Kết quả", []))
    if errors:
        parts.append(section("Lỗi", [f"- `{name}`: {reason}" for name, reason in errors.items()]))
    return disclaimer.add_to_markdown("\n\n".join(parts))


def write_reconcile_report(
    path: Path,
    results: Sequence[ReconcileResult],
    *,
    run_id: str,
    errors: Mapping[str, str] | None = None,
) -> None:
    """Ghi báo cáo ra `path`, tạo thư mục nếu cần."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        render_reconcile_report(results, run_id=run_id, errors=errors), encoding="utf-8"
    )
