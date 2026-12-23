"""Báo cáo đối chiếu: số liệu, kết luận, dòng lệch lớn nhất, tỷ số trung vị và tuyên bố miễn trừ."""

from datetime import date
from typing import Any

from stock_analysis.core.models import ReconcileResult, ReconcileRow
from stock_analysis.reporting.disclaimer import ENGLISH, VIETNAMESE
from stock_analysis.reporting.reconcile_report import render_reconcile_report

RUN = "00000000-0000-4000-8000-000000000001"


def row(day: int, close_b: float) -> ReconcileRow:
    return ReconcileRow(
        day=date(2026, 11, day),
        close_a=100.0,
        close_b=close_b,
        volume_a=1000.0,
        volume_b=1000.0,
        close_rel_diff=abs(100.0 - close_b) / 100.0,
        volume_rel_diff=0.0,
    )


def result(**changes: Any) -> ReconcileResult:
    values: dict[str, Any] = {
        "symbol": "VCB",
        "source_a": "csv_cafef",
        "source_b": "backup",
        "date_from": date(2026, 11, 2),
        "date_to": date(2026, 11, 27),
        "sessions": 20,
        "compared": 18,
        "only_a": 1,
        "only_b": 1,
        "close_mismatch": 2,
        "volume_mismatch": 0,
        "missing_rate": 0.1,
        "mismatch_rate": 2 / 18,
        "verdict": "FAIL",
        "median_ratio": 1.0,
        "worst": (row(10, 103.0), row(11, 101.0)),
        "thresholds": {"close_rel_tol": 0.005, "max_missing_rate": 0.05},
    }
    values.update(changes)
    return ReconcileResult(**values)


def test_the_report_states_counts_rates_and_verdict() -> None:
    text = render_reconcile_report([result()], run_id=RUN)

    assert RUN in text
    assert "VCB" in text
    assert "csv_cafef" in text
    assert "backup" in text
    assert "FAIL" in text
    for expected in ("18", "10,0%", "11,1%"):  # số ngày so, tỷ lệ thiếu, tỷ lệ lệch
        assert expected in text
    assert "02/11/2026" in text
    assert "27/11/2026" in text


def test_missing_days_of_each_side_are_shown_separately() -> None:
    text = render_reconcile_report([result(only_a=3, only_b=5)], run_id=RUN)

    assert "Chỉ có ở csv_cafef" in text
    assert "3" in text
    assert "Chỉ có ở backup" in text
    assert "5" in text


def test_the_worst_rows_come_with_their_values_in_order() -> None:
    text = render_reconcile_report([result()], run_id=RUN)

    assert "10/11/2026" in text
    assert "11/11/2026" in text
    assert text.index("10/11/2026") < text.index("11/11/2026")
    assert "103" in text


def test_the_median_ratio_and_the_thresholds_are_shown() -> None:
    text = render_reconcile_report([result(median_ratio=1000.0)], run_id=RUN)

    assert "1000" in text  # lệch đơn vị (nghìn đồng) lộ ra ở tỷ số trung vị
    assert "close_rel_tol" in text
    assert "max_missing_rate" in text


def test_the_disclaimer_is_always_present() -> None:
    for text in (
        render_reconcile_report([result()], run_id=RUN),
        render_reconcile_report([], run_id=RUN),
    ):
        assert VIETNAMESE in text
        assert ENGLISH in text


def test_a_no_data_result_says_there_were_no_common_days() -> None:
    empty = result(
        date_from=None,
        date_to=None,
        sessions=0,
        compared=0,
        only_a=0,
        only_b=0,
        close_mismatch=0,
        missing_rate=0.0,
        mismatch_rate=0.0,
        verdict="NO_DATA",
        median_ratio=None,
        worst=(),
    )

    text = render_reconcile_report([empty], run_id=RUN)

    assert "NO_DATA" in text
    assert "không có ngày chung" in text


def test_errors_of_symbols_and_sources_are_listed() -> None:
    text = render_reconcile_report(
        [], run_id=RUN, errors={"VCB": "nguồn backup không có mã này", "backup": "HTTP 503"}
    )

    assert "VCB" in text
    assert "HTTP 503" in text
