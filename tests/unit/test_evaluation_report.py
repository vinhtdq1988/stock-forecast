"""Báo cáo chấm điểm Markdown: tuyên bố miễn trừ, từ ngữ, danh sách chưa chấm, ghi trọn file."""

import os
from datetime import UTC, date, datetime
from pathlib import Path

import pytest

from stock_analysis.reporting import disclaimer
from stock_analysis.reporting.evaluation_report import (
    EvaluationReportData,
    FlaggedRow,
    PendingRow,
    SummaryRow,
    render_evaluation_report,
    write_evaluation_report,
)

NOW = datetime(2026, 12, 21, 10, tzinfo=UTC)
BASELINES = {
    "random": 0.31,
    "majority": 0.42,
    "persistence": 0.38,
    "buy_hold": 0.25,
    "climatology": 0.42,
}


def data(**changes: object) -> EvaluationReportData:
    values: dict[str, object] = {
        "run_id": "6b0c0b0e-2d0f-4f2e-9c53-0a7a6f1d7c11",
        "created_at": NOW,
        "data_day": date(2020, 4, 30),
        "scored": 12,
        "superseded": 0,
        "summary": (
            SummaryRow("AAA", "h5", 40, 0.45, 0.71, BASELINES),
            SummaryRow("AAA", "h20", 0, None, None, {}),
        ),
        "flagged": (
            FlaggedRow(
                "BBB", "h5", date(2020, 2, 3), date(2020, 2, 10), "unevaluable", "mã tạm ngừng"
            ),
            FlaggedRow(
                "AAA", "h20", date(2020, 2, 12), date(2020, 3, 11), "suspect", "Q_PRICE_JUMP"
            ),
        ),
        "pending": (
            PendingRow("AAA", "h5", date(2020, 4, 28), "chưa đáo hạn: cần 5 phiên sau 2020-04-28"),
        ),
        "errors": {},
        "warnings": (),
        **changes,
    }
    return EvaluationReportData(**values)  # type: ignore[arg-type]  # **dict có kiểu rộng


def test_the_report_carries_the_bilingual_disclaimer() -> None:
    text = render_evaluation_report(data())

    assert disclaimer.VIETNAMESE in text
    assert disclaimer.ENGLISH in text


def test_the_report_says_confidence_score_and_never_probability() -> None:
    text = render_evaluation_report(data())

    assert "điểm tin cậy" in text
    assert "xác suất" not in text.lower()
    assert "probability" not in text.lower().replace(disclaimer.ENGLISH.lower(), "")


def test_the_table_puts_the_baselines_next_to_the_model() -> None:
    text = render_evaluation_report(data())

    header = next(line for line in text.splitlines() if line.startswith("| Mã | Khung"))
    for name in BASELINES:
        assert name in header
    row = next(line for line in text.splitlines() if line.startswith("| AAA | h5 | 40"))
    assert "0.45" in row or "45" in row
    assert "0.42" in row or "42" in row


def test_unevaluable_suspect_and_pending_forecasts_are_listed_with_reasons() -> None:
    text = render_evaluation_report(data())

    assert "mã tạm ngừng" in text
    assert "Q_PRICE_JUMP" in text
    assert "chưa đáo hạn: cần 5 phiên" in text
    for name in ("unevaluable", "suspect"):
        assert name in text
    assert "Chờ dữ liệu" in text


def test_a_section_without_content_says_so() -> None:
    text = render_evaluation_report(data(flagged=(), pending=()))

    assert "Không có." in text


def test_errors_and_warnings_are_listed() -> None:
    text = render_evaluation_report(
        data(errors={"BBB": "ValueError: hỏng"}, warnings=("code chưa commit",))
    )

    assert "BBB: ValueError: hỏng" in text
    assert "code chưa commit" in text


def test_the_file_is_written_whole(tmp_path: Path) -> None:
    path = tmp_path / "evaluation" / "run.md"

    write_evaluation_report(path, data())

    assert path.read_text(encoding="utf-8") == render_evaluation_report(data())
    assert [p.name for p in path.parent.iterdir()] == ["run.md"]


def test_a_failed_write_leaves_no_file_and_keeps_the_old_one(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "evaluation" / "run.md"
    path.parent.mkdir()
    path.write_text("bản cũ", encoding="utf-8")

    def broken(source: object, target: object) -> None:
        raise OSError("hết chỗ")

    monkeypatch.setattr(os, "replace", broken)
    with pytest.raises(OSError, match="hết chỗ"):
        write_evaluation_report(path, data())

    assert path.read_text(encoding="utf-8") == "bản cũ"
    assert [p.name for p in path.parent.iterdir()] == ["run.md"]


def test_a_new_file_that_fails_is_not_left_half_written(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "evaluation" / "new.md"

    def broken(source: object, target: object) -> None:
        raise OSError("hết chỗ")

    monkeypatch.setattr(os, "replace", broken)
    with pytest.raises(OSError, match="hết chỗ"):
        write_evaluation_report(path, data())

    assert not path.exists()
    assert list(path.parent.iterdir()) == []
