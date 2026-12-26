"""Dấu vân tay dữ liệu đầu vào (`data-model.md`)."""

from dataclasses import replace
from datetime import date
from typing import Any

import pandas as pd
import pytest

from stock_analysis.core.extra_data import ExtraData
from stock_analysis.core.fingerprint import data_fingerprint
from stock_analysis.core.models import CorporateAction
from tests.helpers.analysis import price_table
from tests.helpers.bars import rising, sideways
from tests.helpers.extra_data import full_extra

BARS = price_table(rising(100)).assign(
    symbol="MBB", derived=False, file_id="cafef:raw:1", ingested_at="2024-01-01T00:00:00Z"
)
INDEX = price_table(sideways(100))
DAYS = [day.date() for day in BARS["date"]]
START, AS_OF = DAYS[10], DAYS[80]


def dividend(day: date, amount: float = 500.0) -> CorporateAction:
    return CorporateAction(
        symbol="MBB", ex_date=day, type="cash_dividend", amount=amount, source="manual"
    )


ACTIONS = [dividend(DAYS[30]), dividend(DAYS[60])]


def fingerprint(**changes: Any) -> str:
    arguments: dict[str, Any] = {"bars": BARS, "actions": ACTIONS, "index_bars": INDEX}
    return data_fingerprint(history_start=START, as_of=AS_OF, **{**arguments, **changes})


def edited(table: pd.DataFrame, row: int, column: str, value: Any) -> pd.DataFrame:
    result = table.copy()
    result.loc[row, column] = value
    return result


def test_it_is_a_sha256() -> None:
    assert len(fingerprint()) == 64


def test_row_and_action_order_do_not_matter() -> None:
    shuffled = BARS.sample(frac=1, random_state=1)

    assert fingerprint(bars=shuffled, actions=ACTIONS[::-1]) == fingerprint()


@pytest.mark.parametrize(
    "changes",
    [
        {"bars": edited(BARS, 50, "close", 1.0)},
        {"bars": edited(BARS, 50, "volume", 1)},
        {"bars": edited(BARS, 50, "derived", True)},
        {"bars": BARS.drop(index=50)},
        {"index_bars": edited(INDEX, 50, "close", 1.0)},
        {"actions": ACTIONS[:1]},
        {"actions": [ACTIONS[0], dividend(DAYS[60], 600.0)]},
    ],
)
def test_a_change_inside_the_range_changes_the_value(changes: dict[str, Any]) -> None:
    assert fingerprint(**changes) != fingerprint()


def test_extra_data_counts_only_when_it_is_given_and_only_up_to_the_day() -> None:
    """Nơi gọi chỉ đưa dữ liệu bổ sung khi phương pháp đang bật có dùng (spec 003, US4)."""
    extra = full_extra(DAYS)
    future = replace(
        extra, flows=tuple(replace(i, foreign_net=0.0) if i.day > AS_OF else i for i in extra.flows)
    )
    past = replace(extra, flows=(replace(extra.flows[0], foreign_net=0.0), *extra.flows[1:]))

    assert fingerprint(extra=None) == fingerprint()
    # Chưa có dòng nào thì giống như không dùng, để mã không đổi chỉ vì bật phương pháp.
    assert fingerprint(extra=ExtraData()) == fingerprint()
    assert fingerprint(extra=extra) != fingerprint()
    assert fingerprint(extra=future) == fingerprint(extra=extra)
    assert fingerprint(extra=past) != fingerprint(extra=extra)


@pytest.mark.parametrize(
    "changes",
    [
        {"bars": BARS.assign(file_id="khác", ingested_at="2030-01-01T00:00:00Z")},
        {"bars": edited(BARS, 90, "close", 1.0)},
        {"bars": edited(BARS, 5, "close", 1.0)},
        {"index_bars": edited(INDEX, 90, "close", 1.0)},
        {"actions": [*ACTIONS, dividend(DAYS[90])]},
        {"actions": [*ACTIONS, dividend(DAYS[5])]},
    ],
)
def test_other_changes_do_not(changes: dict[str, Any]) -> None:
    assert fingerprint(**changes) == fingerprint()
