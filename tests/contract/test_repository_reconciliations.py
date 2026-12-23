"""Kho kết quả đối chiếu: ghi chỉ-thêm, đọc lại nguyên vẹn, lấy kết quả mới nhất của mã."""

import sqlite3
from datetime import UTC, date, datetime, timedelta
from typing import Any

import pytest

from stock_analysis.adapters.storage.sqlite.repository import SqliteRepository
from stock_analysis.core.models import ReconcileResult, ReconcileRow

NOW = datetime(2026, 12, 1, 22, 0, tzinfo=UTC)
RUN_1 = "00000000-0000-4000-8000-000000000001"
RUN_2 = "00000000-0000-4000-8000-000000000002"


def result(symbol: str = "VCB", **changes: Any) -> ReconcileResult:
    values: dict[str, Any] = {
        "symbol": symbol,
        "source_a": "csv_cafef",
        "source_b": "backup",
        "date_from": date(2026, 11, 2),
        "date_to": date(2026, 11, 27),
        "sessions": 20,
        "compared": 19,
        "only_a": 1,
        "only_b": 0,
        "close_mismatch": 2,
        "volume_mismatch": 1,
        "missing_rate": 0.05,
        "mismatch_rate": 2 / 19,
        "verdict": "FAIL",
        "median_ratio": 1.0,
        "worst": (
            ReconcileRow(
                day=date(2026, 11, 10),
                close_a=100.0,
                close_b=101.5,
                volume_a=1000.0,
                volume_b=1000.0,
                close_rel_diff=0.015,
                volume_rel_diff=0.0,
            ),
        ),
        "thresholds": {"close_rel_tol": 0.005, "max_missing_rate": 0.05},
    }
    values.update(changes)
    return ReconcileResult(**values)


def test_a_saved_result_is_read_back_whole(repository: SqliteRepository) -> None:
    repository.save_results(RUN_1, [result()], at=NOW)

    [loaded] = repository.latest_results("VCB")

    assert loaded == result().model_copy(update={"run_id": RUN_1, "created_at": NOW})
    assert loaded.worst[0].close_rel_diff == 0.015
    assert loaded.thresholds == {"close_rel_tol": 0.005, "max_missing_rate": 0.05}


def test_a_symbol_without_results_gives_an_empty_list(repository: SqliteRepository) -> None:
    assert repository.latest_results("VCB") == []


def test_latest_results_are_those_of_the_newest_run_of_the_symbol(
    repository: SqliteRepository,
) -> None:
    repository.save_results(RUN_1, [result(verdict="FAIL"), result("FPT")], at=NOW)
    repository.save_results(RUN_2, [result(verdict="PASS")], at=NOW + timedelta(days=1))

    [vcb] = repository.latest_results("VCB")
    [fpt] = repository.latest_results("FPT")

    assert (vcb.run_id, vcb.verdict) == (RUN_2, "PASS")
    assert fpt.run_id == RUN_1  # mỗi mã lấy lần chạy mới nhất của chính nó


def test_several_source_pairs_of_one_run_are_all_returned(repository: SqliteRepository) -> None:
    repository.save_results(
        RUN_1, [result(source_b="one"), result(source_b="two", verdict="PASS")], at=NOW
    )

    assert sorted(r.source_b for r in repository.latest_results("VCB")) == ["one", "two"]


def test_a_result_cannot_be_saved_twice(repository: SqliteRepository) -> None:
    repository.save_results(RUN_1, [result()], at=NOW)

    with pytest.raises(sqlite3.IntegrityError):
        repository.save_results(RUN_1, [result()], at=NOW)


def test_a_no_data_result_without_dates_is_stored(repository: SqliteRepository) -> None:
    empty = result(
        date_from=None,
        date_to=None,
        sessions=0,
        compared=0,
        only_a=0,
        close_mismatch=0,
        volume_mismatch=0,
        missing_rate=0.0,
        mismatch_rate=0.0,
        verdict="NO_DATA",
        median_ratio=None,
        worst=(),
    )
    repository.save_results(RUN_1, [empty], at=NOW)

    [loaded] = repository.latest_results("VCB")

    assert loaded.verdict == "NO_DATA"
    assert (loaded.date_from, loaded.median_ratio, loaded.worst) == (None, None, ())
