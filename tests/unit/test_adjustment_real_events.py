"""Giá điều chỉnh của bốn sự kiện thật lệch không quá 0,1% so với tính tay (SC-003)."""

from datetime import date
from pathlib import Path
from typing import Any

import pandas as pd
import pytest
import yaml

from stock_analysis.core.adjustment.series import adjust_series
from stock_analysis.core.models import CorporateAction

FILE = Path(__file__).resolve().parents[1] / "fixtures" / "real_events.yaml"
EVENTS: list[dict[str, Any]] = yaml.safe_load(FILE.read_text(encoding="utf-8"))


def test_there_are_enough_events_with_at_least_one_share_issue() -> None:
    types = {event["type"] for case in EVENTS for event in case["events"]}

    assert len(EVENTS) >= 3
    assert types & {"stock_dividend", "bonus_share", "rights_issue"}


def test_at_least_three_events_cite_an_official_announcement() -> None:
    """SC-003: số liệu phải được đối chiếu công bố chính thức, không chỉ so với phép tính tay."""
    cited = [case for case in EVENTS if str(case.get("source_ref") or "").strip()]
    share_issues = [
        case
        for case in cited
        if {event["type"] for event in case["events"]}
        & {"stock_dividend", "bonus_share", "rights_issue"}
    ]

    assert len(cited) >= 3, (
        f"Chỉ {len(cited)}/{len(EVENTS)} sự kiện có source_ref; cần tra công bố chính thức (T348)"
    )
    assert share_issues, "Chưa có sự kiện cổ tức cổ phiếu hoặc phát hành thêm nào có source_ref"


@pytest.mark.parametrize("case", EVENTS, ids=lambda case: f"{case['symbol']}-{case['ex_date']}")
def test_adjusted_price_matches_the_hand_calculation(case: dict[str, Any]) -> None:
    previous: date = case["previous_date"]
    close = float(case["previous_close"])
    days = pd.to_datetime([previous, case["ex_date"]])
    bars = pd.DataFrame(
        {
            "symbol": case["symbol"],
            "date": days,
            **{name: [close, close] for name in ("open", "high", "low", "close")},
            "volume": [100, 100],
        }
    )
    actions = [
        CorporateAction(
            symbol=case["symbol"],
            ex_date=case["ex_date"],
            source="manual",
            seq=number,
            **event,
        )
        for number, event in enumerate(case["events"], start=1)
    ]

    adjusted = adjust_series(bars, actions, as_of=case["ex_date"])

    assert adjusted["close"].iloc[0] == pytest.approx(case["adjusted_close"], rel=0.001)
    assert adjusted["adj_factor"].iloc[0] == pytest.approx(case["factor"], rel=0.001)
    assert adjusted["close"].iloc[1] == close
