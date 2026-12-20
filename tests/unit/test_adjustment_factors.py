"""Hệ số điều chỉnh theo từng loại sự kiện, tính tay (F3.03 bước 1–2)."""

from datetime import date
from typing import Any

import pytest

from stock_analysis.core.adjustment.factors import (
    ADJUSTMENT_VERSION,
    DayFactor,
    PreviousSession,
    cumulative,
    day_factors,
)
from stock_analysis.core.errors import SourceDataError
from stock_analysis.core.models import CorporateAction

DAY = date(2024, 6, 10)
EARLIER = date(2024, 3, 4)


def action(type_: str, day: date = DAY, **fields: Any) -> CorporateAction:
    source = "csv_cafef" if type_ == "inferred" else "manual"
    values = {"symbol": "VNM", "ex_date": day, "type": type_, "source": source, **fields}
    return CorporateAction.model_validate(values)


def factor(*actions: CorporateAction, close: float = 20_000.0) -> tuple[float, float]:
    (result,) = day_factors(actions, lambda _: PreviousSession(close))
    assert result.ex_date == actions[0].ex_date
    return result.price, result.volume


@pytest.mark.parametrize(
    ("event", "price", "volume"),
    [
        (action("cash_dividend", amount=1000), 0.95, 1.0),
        (action("stock_dividend", ratio=0.35), 1 / 1.35, 1.35),
        (action("bonus_share", ratio=0.25), 0.8, 1.25),
        (action("split", ratio=1), 0.5, 2.0),
        # (20.000 + 0,5 × 10.000) / (1,5 × 20.000)
        (action("rights_issue", ratio=0.5, price=10_000), 25_000 / 30_000, 1.5),
    ],
)
def test_each_type_matches_the_hand_calculation(
    event: CorporateAction, price: float, volume: float
) -> None:
    assert factor(event) == pytest.approx((price, volume))


def test_bonus_and_rights_on_one_day_are_combined_not_multiplied() -> None:
    price, volume = factor(
        action("bonus_share", ratio=0.2),
        action("rights_issue", ratio=0.5, price=10_000),
        close=40_000,
    )

    assert price == pytest.approx(45_000 / 68_000)
    assert volume == pytest.approx(1.7)


def test_two_cash_dividends_on_one_day_are_added() -> None:
    price, volume = factor(
        action("cash_dividend", amount=1500),
        action("cash_dividend", amount=950, seq=2),
        close=72_900,
    )

    assert (price, volume) == pytest.approx((70_450 / 72_900, 1.0))


def test_an_inferred_event_uses_its_factor_and_needs_no_previous_price() -> None:
    (result,) = day_factors([action("inferred", factor=0.6689)], lambda _: None)

    assert (result.price, result.volume) == (0.6689, 1.0)


def test_days_are_returned_oldest_first_each_with_its_own_previous_close() -> None:
    closes = {DAY: 20_000.0, EARLIER: 10_000.0}

    result = day_factors(
        [action("cash_dividend", amount=1000), action("cash_dividend", EARLIER, amount=1000)],
        lambda day: PreviousSession(closes[day]),
    )

    assert [(f.ex_date, f.price) for f in result] == [(EARLIER, 0.9), (DAY, 0.95)]


def test_a_previous_adjusted_close_is_turned_back_into_the_raw_price() -> None:
    # Phiên liền trước chỉ có giá điều chỉnh: P = adj × (1 + R) / F + D − Σ r·S, với F là hệ
    # số của các ngày muộn hơn.
    later = action("inferred", factor=0.8)
    raw_close, ratio, issue = 40_000.0, 0.5, 10_000.0
    own = (raw_close + ratio * issue) / (raw_close * (1 + ratio))
    adjusted_close = raw_close * own * 0.8

    result = day_factors(
        [later, action("rights_issue", EARLIER, ratio=ratio, price=issue)],
        lambda _: PreviousSession(adjusted_close, adjusted=True),
    )

    assert result[0].price == pytest.approx(own)


def test_an_event_without_any_earlier_price_is_left_out() -> None:
    assert day_factors([action("cash_dividend", amount=1000)], lambda _: None) == []


def test_a_dividend_larger_than_the_price_is_an_error() -> None:
    with pytest.raises(SourceDataError, match="VNM"):
        factor(action("cash_dividend", amount=25_000))


def test_cumulative_factor_multiplies_every_later_day() -> None:
    factors = [DayFactor(EARLIER, 0.5, 2.0), DayFactor(DAY, 0.9, 1.0)]

    price, volume = cumulative(factors, [date(2024, 3, 1), EARLIER, date(2024, 6, 7), DAY])

    assert price.tolist() == pytest.approx([0.45, 0.9, 0.9, 1.0])
    assert volume.tolist() == pytest.approx([2.0, 1.0, 1.0, 1.0])
    assert cumulative([], [DAY])[0].tolist() == [1.0]


def test_the_adjustment_method_declares_its_version() -> None:
    assert ADJUSTMENT_VERSION.startswith("adjustment@")
