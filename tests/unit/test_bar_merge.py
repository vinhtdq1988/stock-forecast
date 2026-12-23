"""Sáu tình huống khi nạp giá (`data-model.md`, mục `daily_bars`)."""

from datetime import datetime, time
from typing import Any

import pandas as pd
import pytest

from stock_analysis.core.bar_merge import closed_sessions, merge_bars
from tests.helpers.clock import VIETNAM

FIRST = datetime(2024, 6, 27, 22, tzinfo=VIETNAM)
SECOND = datetime(2024, 6, 28, 22, tzinfo=VIETNAM)


def bars(*rows: dict[str, Any], file_id: str = "f2", fetched: datetime = SECOND) -> pd.DataFrame:
    defaults = {
        "symbol": "VCB",
        "open": 10.0,
        "high": 12.0,
        "low": 9.0,
        "close": 11.0,
        "volume": 100,
        "derived": False,
        "source": "csv_cafef",
        "ingested_at": fetched,
        "file_id": file_id,
    }
    frame = pd.DataFrame([{**defaults, **row} for row in rows], columns=["date", *defaults])
    return frame.assign(date=pd.to_datetime(frame["date"]))


def stored(*rows: dict[str, Any]) -> pd.DataFrame:
    return bars(*rows, file_id="f1", fetched=FIRST)


def days(frame: pd.DataFrame) -> list[str]:
    return [f"{day:%Y-%m-%d}" for day in frame["date"]]


def test_new_session_is_added() -> None:
    changes = merge_bars(
        stored({"date": "2024-06-27"}), bars({"date": "2024-06-27"}, {"date": "2024-06-28"})
    )

    assert days(changes.inserted) == ["2024-06-28"]
    assert changes.updated.empty
    assert changes.history.empty
    assert (changes.unchanged, changes.missing, changes.warnings) == (1, (), ())


def test_identical_values_do_nothing() -> None:
    changes = merge_bars(stored({"date": "2024-06-27"}), bars({"date": "2024-06-27"}))

    assert changes.inserted.empty
    assert changes.updated.empty
    assert changes.history.empty
    assert changes.unchanged == 1


@pytest.mark.parametrize("column", ["open", "high", "low", "close", "volume"])
def test_changed_value_is_replaced_with_history_and_warning(column: str) -> None:
    changes = merge_bars(stored({"date": "2024-06-27"}), bars({"date": "2024-06-27", column: 500}))

    assert changes.updated[column].tolist() == [500]
    assert changes.updated["file_id"].tolist() == ["f2"]
    assert changes.history[column].tolist() != [500]
    assert changes.history["file_id"].tolist() == ["f1"]
    assert changes.history["reason"].tolist() == ["source_revision"]
    assert changes.history["replaced_by_file_id"].tolist() == ["f2"]
    assert changes.history["replaced_at"].tolist() == [SECOND]
    assert "2024-06-27" in changes.warnings[0]


def test_a_different_price_from_another_source_is_a_source_switch_not_a_revision() -> None:
    changes = merge_bars(
        stored({"date": "2024-06-27", "source": "backup"}),
        bars({"date": "2024-06-27", "close": 500}),
    )

    assert changes.updated["close"].tolist() == [500]
    assert changes.history["source"].tolist() == ["backup"]
    assert changes.history["reason"].tolist() == ["source_switch"]
    assert len(changes.warnings) == 1
    assert "Đổi nguồn" in changes.warnings[0]
    assert "2024-06-27" in changes.warnings[0]
    assert "Nguồn sửa giá" not in changes.warnings[0]


def test_the_same_source_with_a_different_price_is_still_a_revision() -> None:
    changes = merge_bars(
        stored({"date": "2024-06-27", "source": "backup"}),
        bars({"date": "2024-06-27", "close": 500, "source": "backup"}),
    )

    assert changes.history["reason"].tolist() == ["source_revision"]
    assert "Nguồn sửa giá" in changes.warnings[0]
    assert not any("Đổi nguồn" in warning for warning in changes.warnings)


def test_a_switch_and_a_revision_in_one_file_get_one_warning_each() -> None:
    changes = merge_bars(
        stored(
            {"date": "2024-06-26", "source": "backup"},
            {"date": "2024-06-27"},
        ),
        bars({"date": "2024-06-26", "close": 500}, {"date": "2024-06-27", "close": 600}),
    )

    reasons = dict(zip(days(changes.history), changes.history["reason"], strict=True))
    assert reasons == {"2024-06-26": "source_switch", "2024-06-27": "source_revision"}
    assert sum("Đổi nguồn" in warning for warning in changes.warnings) == 1
    assert sum("Nguồn sửa giá" in warning for warning in changes.warnings) == 1


def test_real_price_replaces_a_derived_one_without_a_source_warning() -> None:
    changes = merge_bars(
        stored({"date": "2024-06-27", "derived": True}), bars({"date": "2024-06-27"})
    )

    assert changes.updated["derived"].tolist() == [False]
    assert changes.history["reason"].tolist() == ["derived_replaced"]
    assert changes.warnings == ()


def test_sessions_missing_from_the_new_file_are_kept_and_reported() -> None:
    changes = merge_bars(
        stored({"date": "2024-06-25"}, {"date": "2024-06-26", "derived": True}),
        bars({"date": "2024-06-27"}),
    )

    assert [f"{day:%Y-%m-%d}" for day in changes.missing] == ["2024-06-25"]
    assert changes.history.empty
    assert "2024-06-25" in changes.warnings[0]


def test_first_load_adds_everything() -> None:
    changes = merge_bars(stored().iloc[0:0], bars({"date": "2024-06-27"}))

    assert days(changes.inserted) == ["2024-06-27"]
    assert changes.warnings == ()


@pytest.mark.parametrize(
    ("fetched", "kept"),
    [
        (datetime(2024, 6, 28, 15, 14, tzinfo=VIETNAM), ["2024-06-27"]),
        (datetime(2024, 6, 28, 15, 15, tzinfo=VIETNAM), ["2024-06-27", "2024-06-28"]),
        (datetime(2024, 6, 29, 1, 0, tzinfo=VIETNAM), ["2024-06-27", "2024-06-28"]),
    ],
)
def test_session_is_not_stored_before_its_cutoff_time(fetched: datetime, kept: list[str]) -> None:
    frame = bars({"date": "2024-06-27"}, {"date": "2024-06-28"})

    result, dropped = closed_sessions(
        frame, fetched_at=fetched, cutoff=time(15, 15), timezone="Asia/Ho_Chi_Minh"
    )

    assert days(result) == kept
    assert len(dropped) == 2 - len(kept)
