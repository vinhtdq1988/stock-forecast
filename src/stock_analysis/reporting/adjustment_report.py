"""Báo cáo đối chiếu sự kiện doanh nghiệp và giá điều chỉnh (F3.03 bước 6)."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

import yaml

from stock_analysis.core.adjustment.merge import CONFLICT_PREFIX
from stock_analysis.core.errors import ConfigError
from stock_analysis.core.models import AdjustmentMismatch, MismatchKind, QualityIssue
from stock_analysis.reporting.quality_report import (
    SINGLE_SOURCE_NOTE,
    section,
    table,
    write_markdown,
)

UNEXPLAINED = "chưa giải thích"


@dataclass(frozen=True)
class SymbolSection:
    """Số liệu của một mã đưa vào báo cáo."""

    symbol: str
    sessions: int
    verified: int
    unverified: int
    mismatches: Sequence[AdjustmentMismatch]
    jumps: Sequence[QualityIssue]


def load_notes(path: Path) -> dict[tuple[str, date], str]:
    """Lời giải thích theo `(mã, ngày)`. Không có file hoặc file rỗng thì không có lời nào."""
    if not path.exists():
        return {}
    try:
        entries = yaml.safe_load(path.read_text(encoding="utf-8-sig")) or []
        notes = {}
        for entry in entries:
            day = entry["change_date"]
            if type(day) is not date:
                raise ValueError(f"change_date phải là ngày dạng YYYY-MM-DD: {day!r}")
            notes[str(entry["symbol"]).strip().upper(), day] = str(entry["explanation"])
    except (OSError, ValueError, TypeError, KeyError, yaml.YAMLError) as error:
        raise ConfigError(
            f"Không đọc được file giải thích {path}: mỗi mục cần symbol, change_date và "
            f"explanation ({error!r})"
        ) from error
    return notes


def _number(value: float | None) -> str | None:
    return None if value is None else f"{value:.6f}"


def write_adjustment_report(
    path: Path,
    *,
    run_id: str,
    created_at: datetime,
    history_start: date,
    symbols: Sequence[SymbolSection],
    skipped: Mapping[str, Sequence[str]],
    errors: Mapping[str, str],
    warnings: Sequence[str],
) -> None:
    def of_kind(kind: MismatchKind) -> list[AdjustmentMismatch]:
        return [m for item in symbols for m in item.mismatches if m.kind == kind]

    def listing(header: list[str], rows: Sequence[Sequence[object]]) -> list[str]:
        return [table(header, rows)] if rows else []

    summary = [
        [
            item.symbol,
            item.sessions,
            item.verified,
            item.unverified,
            sum(m.kind == "missing_day" for m in item.mismatches),
            sum(m.kind == "price_mismatch" for m in item.mismatches),
            len(item.jumps),
        ]
        for item in symbols
    ]
    prices = [
        [
            m.symbol,
            m.change_date,
            _number(m.own_factor),
            _number(m.source_factor),
            m.affected_sessions,
            m.explanation or UNEXPLAINED,
        ]
        for m in of_kind("price_mismatch")
    ]
    missing = [
        [m.symbol, m.change_date, m.explanation or UNEXPLAINED] for m in of_kind("missing_day")
    ]
    inferred = [
        [
            m.symbol,
            m.change_date,
            _number(m.own_factor),
            m.affected_sessions,
            m.explanation or UNEXPLAINED,
        ]
        for m in of_kind("inferred")
    ]
    jumps = [[j.symbol, j.date, j.value] for item in symbols for j in item.jumps]
    conflicts = [w.removeprefix(CONFLICT_PREFIX) for w in warnings if w.startswith(CONFLICT_PREFIX)]
    other_warnings = [w for w in warnings if not w.startswith(CONFLICT_PREFIX)]
    # Mục này chỉ hiện khi có xung đột (khác các mục khác, vốn in “Không có” khi rỗng).
    conflict_sections = (
        [
            section(
                "Xung đột nguồn",
                [
                    "Sự kiện nhập tay khác số liệu của nguồn ngoài. Hệ thống dùng bản nhập tay.",
                    "",
                    *(f"- {c}" for c in conflicts),
                ],
            )
        ]
        if conflicts
        else []
    )

    write_markdown(
        path,
        [
            "# Báo cáo đối chiếu sự kiện doanh nghiệp",
            f"- Lần chạy: `{run_id}`\n- Thời điểm: {created_at:%Y-%m-%d %H:%M}",
            SINGLE_SOURCE_NOTE,
            section(
                "Tổng hợp",
                [
                    table(
                        [
                            "Mã",
                            "Phiên",
                            "Ngày đã xác minh",
                            "Ngày chưa xác minh",
                            "Phiên chỉ có ở một bên",
                            "Ngày lệch giá",
                            "Nhảy giá còn lại",
                        ],
                        summary,
                    ),
                    "",
                    f"Số ngày sự kiện và nhảy giá tính từ {history_start}.",
                ],
            ),
            section(
                "Chỗ lệch giá so với CafeF",
                listing(
                    [
                        "Mã",
                        "Ngày",
                        "Hệ số của hệ thống",
                        "Hệ số của nguồn",
                        "Số phiên lệch",
                        "Giải thích",
                    ],
                    prices,
                ),
            ),
            section("Phiên chỉ có ở một bên", listing(["Mã", "Ngày", "Giải thích"], missing)),
            section(
                "Ngày dùng hệ số suy ra, chưa xác minh",
                [
                    "Phép so với CafeF không kiểm được các ngày này. Hệ thống không điều chỉnh "
                    "khối lượng cho chúng, vì không biết số cổ phiếu có đổi hay không.",
                    "",
                    *listing(
                        ["Mã", "Ngày", "Hệ số", "Số phiên bị ảnh hưởng", "Giải thích"], inferred
                    ),
                ]
                if inferred
                else [],
            ),
            section("Nhảy giá còn lại sau điều chỉnh", listing(["Mã", "Ngày", "Mức đổi"], jumps)),
            section("Mã bị bỏ qua", [f"- {s}: {'; '.join(r)}" for s, r in skipped.items()]),
            section("Mã bị lỗi", [f"- {s}: {error}" for s, error in errors.items()]),
            *conflict_sections,
            section("Cảnh báo về sự kiện doanh nghiệp", [f"- {w}" for w in other_warnings]),
        ],
    )
