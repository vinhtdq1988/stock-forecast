"""Báo cáo đối chiếu sự kiện doanh nghiệp: mục “Xung đột nguồn” chỉ hiện khi có (FR-022)."""

from collections.abc import Sequence
from datetime import date, datetime
from pathlib import Path

from stock_analysis.core.adjustment.merge import CONFLICT_PREFIX
from stock_analysis.reporting.adjustment_report import write_adjustment_report
from tests.helpers.clock import VIETNAM

CONFLICT = (
    "VNM 2024-09-24: cash_dividend nhập tay (amount=1500) khác nguồn vendor_x (amount=1400); "
    "dùng bản nhập tay"
)
OTHER = "VNM: sự kiện nhập tay có vẻ lệch ngày"


def report(path: Path, warnings: Sequence[str]) -> str:
    write_adjustment_report(
        path,
        run_id="run-1",
        created_at=datetime(2026, 12, 18, 22, 0, tzinfo=VIETNAM),
        history_start=date(2020, 1, 1),
        symbols=[],
        skipped={},
        errors={},
        warnings=warnings,
    )
    return path.read_text(encoding="utf-8")


def test_the_conflict_section_lists_each_conflict(tmp_path: Path) -> None:
    other = CONFLICT.replace("VNM", "MBB")

    text = report(tmp_path / "a.md", [CONFLICT_PREFIX + CONFLICT, CONFLICT_PREFIX + other])

    assert "Xung đột nguồn" in text
    assert f"- {CONFLICT}" in text
    assert "- MBB 2024-09-24" in text
    assert CONFLICT_PREFIX not in text


def test_there_is_no_conflict_section_without_conflicts(tmp_path: Path) -> None:
    assert "Xung đột nguồn" not in report(tmp_path / "a.md", [])
    assert "Xung đột nguồn" not in report(tmp_path / "b.md", [OTHER])


def test_conflicts_and_other_warnings_stay_in_their_own_sections(tmp_path: Path) -> None:
    text = report(tmp_path / "a.md", [OTHER, CONFLICT_PREFIX + CONFLICT])

    conflict_part, _, warning_part = text.partition("Cảnh báo về sự kiện doanh nghiệp")
    assert CONFLICT in conflict_part
    assert OTHER in warning_part
    assert CONFLICT not in warning_part
    assert OTHER not in conflict_part
