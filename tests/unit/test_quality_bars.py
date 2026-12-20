"""Bốn quy tắc về từng dòng giá (F3.02). Dữ liệu sai được cố ý dựng sẵn."""

from datetime import date

import pandas as pd
import pytest

from stock_analysis.core.quality import bars as rules

Row = tuple[str, str, float, float, float, float, int]
GOOD: Row = ("VCB", "2024-06-27", 90.0, 95.0, 89.0, 92.0, 100)


def frame(*rows: Row) -> pd.DataFrame:
    columns = ["symbol", "date", "open", "high", "low", "close", "volume"]
    table = pd.DataFrame(list(rows), columns=columns)
    table["date"] = pd.to_datetime(table["date"])
    return table


def found(issues: list) -> list[tuple[str, date, str, str]]:
    return [(i.symbol, i.date, i.rule, i.severity) for i in issues]


@pytest.mark.parametrize(
    "prices",
    [
        (90.0, 91.0, 89.0, 92.0),  # đóng cửa cao hơn giá cao nhất
        (93.0, 92.0, 89.0, 91.0),  # mở cửa cao hơn giá cao nhất
        (90.0, 95.0, 91.0, 92.0),  # mở cửa thấp hơn giá thấp nhất
        (93.0, 95.0, 92.5, 92.0),  # đóng cửa thấp hơn giá thấp nhất
    ],
)
def test_ohlc_order_names_the_symbol_day_and_severity(
    prices: tuple[float, float, float, float],
) -> None:
    bad: Row = ("VCB", "2024-06-28", *prices, 100)

    issues = rules.ohlc_order(frame(GOOD, bad))

    assert found(issues) == [("VCB", date(2024, 6, 28), "Q_OHLC_ORDER", "ERROR")]
    assert issues[0].value is not None
    assert issues[0].message


def test_prices_must_be_positive_and_volume_not_negative() -> None:
    issues = rules.non_negative(
        frame(
            GOOD,
            ("MBB", "2024-06-27", 0.0, 95.0, 89.0, 92.0, 100),
            ("MBB", "2024-06-28", 90.0, 95.0, 89.0, 92.0, -1),
            ("SSI", "2024-06-28", 90.0, 95.0, 89.0, 92.0, 0),
        )
    )

    assert found(issues) == [
        ("MBB", date(2024, 6, 27), "Q_NON_NEGATIVE", "ERROR"),
        ("MBB", date(2024, 6, 28), "Q_NON_NEGATIVE", "ERROR"),
    ]


def test_duplicate_symbol_and_day_is_reported_once() -> None:
    other: Row = ("MBB", "2024-06-27", 1.0, 1.0, 1.0, 1.0, 1)

    issues = rules.duplicate_dates(frame(GOOD, other, GOOD, GOOD))

    assert found(issues) == [("VCB", date(2024, 6, 27), "Q_DUPLICATE", "ERROR")]
    assert "3" in issues[0].message


def test_a_row_older_than_the_one_before_it_is_out_of_order() -> None:
    later: Row = ("VCB", "2024-06-28", 90.0, 95.0, 89.0, 92.0, 100)
    # Ngày của mã khác xen giữa không tính.
    other: Row = ("MBB", "2024-06-01", 90.0, 95.0, 89.0, 92.0, 100)

    issues = rules.date_order(frame(later, other, GOOD))

    assert found(issues) == [("VCB", date(2024, 6, 27), "Q_ORDER", "ERROR")]


def test_all_row_rules_run_together_and_good_rows_pass() -> None:
    bad: Row = ("VCB", "2024-06-28", 90.0, 91.0, 89.0, 92.0, -5)

    assert rules.check_bars(frame(GOOD)) == []
    assert rules.check_bars(frame(GOOD).iloc[0:0]) == []
    assert {issue.rule for issue in rules.check_bars(frame(GOOD, bad))} == {
        "Q_OHLC_ORDER",
        "Q_NON_NEGATIVE",
    }
