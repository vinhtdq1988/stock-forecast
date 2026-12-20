"""Quy đổi ngược phiên chỉ thiếu ở file giá gốc (research.md R7)."""

from datetime import date, datetime
from typing import Any

import pandas as pd
import pytest

from stock_analysis.core.adjustment.derive import AdjustedFile, derive_missing
from stock_analysis.core.models import CorporateAction
from tests.helpers.cafef_zip import FIXTURES_DIR
from tests.helpers.clock import VIETNAM

FILE_DAY = date(2026, 12, 18)
FETCHED = datetime(2026, 12, 18, 22, tzinfo=VIETNAM)


def fixture_bars(dataset: str, symbol: str) -> pd.DataFrame:
    table = pd.read_csv(FIXTURES_DIR / f"{dataset}.csv", encoding="utf-8-sig")
    table = table[table["<Ticker>"] == symbol].sort_values("<DTYYYYMMDD>")
    return pd.DataFrame(
        {
            "symbol": symbol,
            "date": pd.to_datetime(table["<DTYYYYMMDD>"].astype(str), format="%Y%m%d"),
            **{n: table[f"<{n.title()}>"] * 1000 for n in ("open", "high", "low", "close")},
            "volume": table["<Volume>"],
            "derived": False,
            "source": "csv_cafef",
            "ingested_at": FETCHED,
            "file_id": f"csv_cafef:{dataset}:one",
        }
    ).reset_index(drop=True)


def events_between(raw: pd.DataFrame, adjusted: pd.DataFrame) -> list[CorporateAction]:
    """Ngày sự kiện và hệ số đọc thẳng từ tỷ số hai giá."""
    both = raw.merge(adjusted, on="date", suffixes=("", "_adjusted"))
    ratio = both["close_adjusted"] / both["close"]
    factor = ratio.shift() / ratio
    moved = (factor - 1).abs() > 0.002
    return [
        CorporateAction(
            symbol=raw["symbol"].iloc[0],
            ex_date=day.date(),
            type="inferred",
            factor=value,
            source="csv_cafef",
        )
        for day, value in zip(both["date"][moved], factor[moved], strict=True)
    ]


def table(rows: dict[str, float], file_id: str = "a") -> pd.DataFrame:
    values = list(rows.values())
    return pd.DataFrame(
        {
            "symbol": "VNM",
            "date": pd.to_datetime(list(rows)),
            **dict.fromkeys(("open", "high", "low", "close"), values),
            "volume": 100,
            "derived": False,
            "source": "csv_cafef",
            "ingested_at": FETCHED,
            "file_id": file_id,
        }
    )


def one_file(bars: pd.DataFrame, end: date = FILE_DAY) -> AdjustedFile:
    return AdjustedFile(end, lambda: bars)


def event(day: date, **fields: Any) -> CorporateAction:
    values = {"symbol": "VNM", "ex_date": day, "source": "manual", **fields}
    return CorporateAction.model_validate(values)


@pytest.mark.parametrize("symbol", ["MBB", "SSI", "STB", "VCB", "VNM"])
def test_hidden_real_sessions_are_rebuilt_within_half_a_percent(symbol: str) -> None:
    raw, adjusted = fixture_bars("raw", symbol), fixture_bars("adjusted", symbol)
    events = events_between(raw, adjusted)
    in_range = raw["date"].between("2023-02-01", "2024-06-01")
    hidden = raw[in_range].iloc[::17]
    wanted = {day.date() for day in hidden["date"]}

    result = derive_missing(raw.drop(hidden.index), [one_file(adjusted)], events, wanted)

    assert result["date"].tolist() == hidden["date"].tolist()
    assert result["derived"].all()
    for name in ("open", "high", "low", "close"):
        error = (result[name].to_numpy() / hidden[name].to_numpy()) - 1
        assert abs(error).max() <= 0.005
    assert result["volume"].tolist() == hidden["volume"].tolist()
    assert set(result["file_id"]) == {"csv_cafef:adjusted:one"}


def test_the_session_right_before_an_event_gets_the_dividend_back() -> None:
    # Giá thật ngày 10/06 là 20.000; cổ tức 1.000 ngày 11/06 nên giá điều chỉnh là 19.000.
    raw = table({"2024-06-07": 21_000.0, "2024-06-11": 19_200.0})
    adjusted = table({"2024-06-07": 19_950.0, "2024-06-10": 19_000.0, "2024-06-11": 19_200.0})
    dividend = event(date(2024, 6, 11), type="cash_dividend", amount=1000)

    result = derive_missing(raw, [one_file(adjusted)], [dividend], {date(2024, 6, 10)})

    assert result["close"].tolist() == pytest.approx([20_000.0])


def test_events_after_the_file_date_are_ignored() -> None:
    raw = table({"2024-06-07": 100.0})
    adjusted = table({"2024-06-07": 90.0, "2024-06-10": 99.0})
    events = [
        event(date(2024, 6, 10), type="inferred", factor=0.9, source="csv_cafef"),
        event(date(2024, 7, 1), type="inferred", factor=0.5, source="csv_cafef"),
    ]

    result = derive_missing(
        raw, [one_file(adjusted, date(2024, 6, 10))], events, {date(2024, 6, 10)}
    )

    assert result["close"].tolist() == [99.0]


def test_the_earliest_file_holding_the_session_is_used() -> None:
    raw = table({"2024-06-07": 100.0})
    target = date(2024, 6, 10)

    def unread() -> pd.DataFrame:
        raise AssertionError("file muộn hơn không được đọc")

    files = [
        AdjustedFile(date(2024, 12, 31), unread),
        one_file(table({"2024-06-10": 101.0}, "first"), date(2024, 6, 12)),
        # Ngày cuối trước phiên cần tìm nên không thể chứa nó.
        AdjustedFile(date(2024, 6, 7), unread),
    ]

    result = derive_missing(raw, files, [], {target})

    assert result[["close", "file_id"]].values.tolist() == [[101.0, "first"]]


def test_a_session_missing_from_both_files_stays_empty() -> None:
    raw = table({"2024-06-07": 100.0})
    adjusted = table({"2024-06-07": 100.0, "2024-06-11": 102.0})

    result = derive_missing(raw, [one_file(adjusted)], [], {date(2024, 6, 10), date(2024, 6, 11)})

    assert result["date"].dt.date.tolist() == [date(2024, 6, 11)]
    assert derive_missing(raw, [], [], {date(2024, 6, 10)}).empty
    assert derive_missing(raw, [one_file(adjusted)], [], set()).empty
