"""Báo cáo chấm điểm dự báo đã đáo hạn, dạng Markdown tiếng Việt (F7.09).

Điểm của mô hình chưa hiệu chỉnh nên báo cáo gọi là “điểm tin cậy”. Báo cáo song ngữ thuộc phần
dashboard (US3).
"""

import os
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

from stock_analysis.backtest.baselines import BASELINES
from stock_analysis.reporting import disclaimer
from stock_analysis.reporting.quality_report import section, table


@dataclass(frozen=True)
class SummaryRow:
    """Số liệu thống kê chính của một (mã, khung): chỉ kết quả `ok` của dự báo thật đầu tiên.

    `baselines` là tỉ lệ đoán đúng nhãn của từng baseline; thiếu khóa là chưa tính được.
    """

    symbol: str
    horizon: str
    n: int
    hit_rate: float | None
    brier: float | None
    baselines: Mapping[str, float | None]


@dataclass(frozen=True)
class FlaggedRow:
    """Một kết quả không đưa vào thống kê chính: `unevaluable` hoặc `suspect`."""

    symbol: str
    horizon: str
    as_of: date
    target_date: date | None
    status: str
    reason: str | None


@dataclass(frozen=True)
class PendingRow:
    """Một dự báo chờ dữ liệu: chưa đáo hạn hoặc chưa có giá ngày đích."""

    symbol: str
    horizon: str
    as_of: date
    reason: str


@dataclass(frozen=True)
class EvaluationReportData:
    """Mọi thứ báo cáo cần; báo cáo không đọc kho dữ liệu."""

    run_id: str
    created_at: datetime
    data_day: date
    scored: int
    superseded: int
    summary: Sequence[SummaryRow]
    flagged: Sequence[FlaggedRow]
    pending: Sequence[PendingRow]
    errors: Mapping[str, str]
    warnings: Sequence[str]


def _percent(value: float | None) -> str | None:
    return None if value is None else f"{value:.1%}"


def _score(value: float | None) -> str | None:
    return None if value is None else f"{value:.3f}"


def render_evaluation_report(data: EvaluationReportData) -> str:
    """Nội dung báo cáo, kèm tuyên bố miễn trừ."""
    summary = [
        [
            row.symbol,
            row.horizon,
            row.n,
            _percent(row.hit_rate),
            _score(row.brier),
            *(_percent(row.baselines.get(name)) for name in BASELINES),
        ]
        for row in data.summary
    ]
    flagged = [
        [r.symbol, r.horizon, r.as_of, r.target_date, r.status, r.reason] for r in data.flagged
    ]
    pending = [[r.symbol, r.horizon, r.as_of, r.reason] for r in data.pending]
    parts = [
        "# Báo cáo chấm điểm dự báo",
        "\n".join(
            [
                f"- Lần chạy: `{data.run_id}`",
                f"- Thời điểm: {data.created_at:%Y-%m-%d %H:%M}",
                f"- Ngày dữ liệu mới nhất: {data.data_day}",
                f"- Đã chấm trong lần này: {data.scored}",
                f"- Chấm lại, có dòng thay thế: {data.superseded}",
            ]
        ),
        "Điểm của mô hình là điểm tin cậy, chưa hiệu chỉnh. Các cột baseline là tỉ lệ đoán đúng "
        "nhãn của năm cách đoán đơn giản (random, majority, persistence, buy_hold, climatology) "
        "trên cùng các dự báo. Mô hình chỉ đáng tin khi hơn các cột này.",
        section(
            "Kết quả theo mã và khung",
            [
                table(
                    [
                        "Mã",
                        "Khung",
                        "Số dự báo",
                        "Đúng nhãn (mô hình)",
                        "Brier (mô hình)",
                        *BASELINES,
                    ],
                    summary,
                ),
                "",
                "Chỉ tính kết quả `ok` của dự báo thật đầu tiên mỗi mã, ngày và khung.",
            ]
            if summary
            else [],
        ),
        section(
            "Không đưa vào thống kê chính (unevaluable, suspect)",
            [
                table(["Mã", "Khung", "Ngày dự báo", "Ngày đích", "Trạng thái", "Lý do"], flagged),
            ]
            if flagged
            else [],
        ),
        section(
            "Chờ dữ liệu",
            [table(["Mã", "Khung", "Ngày dự báo", "Lý do"], pending)] if pending else [],
        ),
        section("Mã bị lỗi", [f"- {symbol}: {error}" for symbol, error in data.errors.items()]),
        section("Cảnh báo", [f"- {warning}" for warning in data.warnings]),
    ]
    return disclaimer.add_to_markdown("\n\n".join(parts))


def write_evaluation_report(path: Path, data: EvaluationReportData) -> None:
    """Ghi trọn file hoặc không ghi gì: viết ra file tạm cạnh đó rồi đổi tên."""
    text = render_evaluation_report(data)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.tmp")
    try:
        temporary.write_text(text, encoding="utf-8")
        os.replace(temporary, path)
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise
