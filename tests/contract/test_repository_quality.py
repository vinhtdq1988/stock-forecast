"""Contract test cho port `ActionRepository` và `QualityRepository`."""

import sqlite3
from datetime import date, datetime
from typing import Any

import pandas as pd
import pytest

from stock_analysis.adapters.storage.sqlite.repository import SqliteRepository
from stock_analysis.core.bar_merge import BarChanges
from stock_analysis.core.models import (
    AdjustmentMismatch,
    CorporateAction,
    Instrument,
    QualityIssue,
    RawFile,
)
from tests.helpers.clock import VIETNAM

FETCHED = datetime(2024, 9, 24, 22, tzinfo=VIETNAM)
DAY = date(2024, 9, 24)
RAW_FILE = RawFile(
    file_id="csv_cafef:adjusted:one",
    source="csv_cafef",
    dataset="adjusted",
    file_date=DAY,
    sha256="0" * 64,
    path="raw/one.zip",
    size_bytes=1,
    fetched_at=FETCHED,
    origin="manual",
)


def action(symbol: str = "VNM", **fields: Any) -> CorporateAction:
    values = {
        "symbol": symbol,
        "ex_date": DAY,
        "type": "cash_dividend",
        "amount": 1500,
        "source": "manual",
        **fields,
    }
    return CorporateAction.model_validate(values)


def issue(run_id: str = "run-1", **fields: Any) -> QualityIssue:
    values = {
        "run_id": run_id,
        "symbol": "VNM",
        "date": DAY,
        "rule": "Q_STALE",
        "severity": "WARN",
        "message": "cũ",
        **fields,
    }
    return QualityIssue.model_validate(values)


def derived_changes(file_id: str = RAW_FILE.file_id) -> BarChanges:
    bars = pd.DataFrame(
        {
            "symbol": "VNM",
            "date": pd.to_datetime([DAY]),
            **dict.fromkeys(("open", "high", "low", "close"), [70_000.0]),
            "volume": [100],
            "derived": [True],
            "file_id": [file_id],
            "ingested_at": [FETCHED],
        }
    )
    return BarChanges(
        inserted=bars,
        updated=bars.iloc[0:0],
        history=bars.iloc[0:0],
        unchanged=0,
        missing=(),
        warnings=(),
    )


@pytest.fixture
def store(repository: SqliteRepository) -> SqliteRepository:
    repository.save_instruments(
        [Instrument(symbol=s, exchange="HOSE", sector="khac") for s in ("MBB", "VNM")]
    )
    repository.save_raw_file(RAW_FILE)
    return repository


def test_two_events_of_one_type_on_one_day_are_both_kept(store: SqliteRepository) -> None:
    events = [action(source_ref="HOSE", verified=True), action(amount=950, seq=2)]

    store.save_symbol_actions("VNM", events)
    store.save_symbol_actions("VNM", events)

    assert store.load_actions("VNM") == events


def test_saving_replaces_the_events_of_that_symbol_only(store: SqliteRepository) -> None:
    inferred = action("MBB", type="inferred", amount=None, factor=0.7407, source="csv_cafef")
    store.save_symbol_actions("MBB", [inferred])
    store.save_symbol_actions("VNM", [action()])

    store.save_symbol_actions("VNM", [])

    assert store.load_actions("VNM") == []
    assert store.load_actions("MBB") == [inferred]


def test_derived_bars_are_written_together_with_the_events(store: SqliteRepository) -> None:
    store.save_symbol_actions("VNM", [action()], derived_changes())

    bars = store.load_bars("VNM")
    assert bars[["close", "derived"]].values.tolist() == [[70_000.0, True]]
    assert store.load_actions("VNM") == [action()]


def test_a_failure_leaves_neither_events_nor_bars(store: SqliteRepository) -> None:
    store.save_symbol_actions("VNM", [action()])

    with pytest.raises(sqlite3.IntegrityError):
        store.save_symbol_actions("VNM", [action(amount=1)], derived_changes("chua-dang-ky"))

    assert store.load_actions("VNM") == [action()]
    assert store.load_bars("VNM").empty


def test_adjusted_bars_and_mismatches_are_replaced_without_duplicates(
    store: SqliteRepository,
) -> None:
    adjusted = pd.DataFrame(
        {
            "symbol": "VNM",
            "date": pd.to_datetime(["2024-09-23", "2024-09-24"]),
            "adj_factor": [0.9664, 1.0],
            "vol_factor": [1.0, 1.0],
            **dict.fromkeys(("open", "high", "low", "close"), [70_450.0, 70_300.0]),
            "volume": [100, 200],
        }
    )
    found = [
        AdjustmentMismatch(symbol="VNM", change_date=DAY, kind="missing_day", affected_sessions=1),
        AdjustmentMismatch(
            symbol="VNM",
            change_date=DAY,
            kind="price_mismatch",
            own_factor=1.0,
            source_factor=0.9664,
            affected_sessions=3,
            explanation="ghi chú",
        ),
    ]

    store.save_symbol_adjustment("VNM", adjusted, found)
    store.save_symbol_adjustment("VNM", adjusted, found)

    loaded = store.load_adjusted_bars("VNM")
    pd.testing.assert_frame_equal(loaded[adjusted.columns], adjusted, check_dtype=False)
    assert store.load_mismatches("VNM") == found
    store.save_symbol_adjustment("VNM", adjusted.iloc[:1], [])
    assert len(store.load_adjusted_bars("VNM")) == 1
    assert store.load_mismatches("VNM") == []


def test_issues_are_read_back_by_run_and_symbol(store: SqliteRepository) -> None:
    store.save_issues([issue(), issue(symbol="MBB", value="3"), issue("run-2")])

    assert [i.symbol for i in store.load_issues(run_id="run-1")] == ["MBB", "VNM"]
    (found,) = store.load_issues(run_id="run-1", symbol="MBB")
    assert found.issue_id is not None
    assert found.model_copy(update={"issue_id": None}) == issue(symbol="MBB", value="3")


def test_the_first_of_two_equal_issues_is_kept(store: SqliteRepository) -> None:
    store.save_issues([issue(), issue(message="khác")])
    store.save_issues([issue(message="khác nữa")])

    assert [i.message for i in store.load_issues()] == ["cũ"]


def test_an_issue_without_a_run_is_refused(store: SqliteRepository) -> None:
    with pytest.raises(sqlite3.IntegrityError):
        store.save_issues([issue().model_copy(update={"run_id": None})])
