"""Chia lịch sử thành đoạn giữa hai ngày sự kiện (R5)."""

from datetime import date

import pandas as pd

from stock_analysis.core.adjustment.series import adjust_series
from stock_analysis.core.models import CorporateAction
from stock_analysis.core.segments import split_segments
from tests.helpers.analysis import price_table
from tests.helpers.bars import rising

BARS = price_table(rising(100))
DAYS = [day.date() for day in BARS["date"]]


def dividend(day: date, amount: float = 500.0) -> CorporateAction:
    return CorporateAction(
        symbol="MBB", ex_date=day, type="cash_dividend", amount=amount, source="manual"
    )


ACTIONS = [dividend(DAYS[30]), dividend(DAYS[60], 700.0)]


def test_history_is_split_at_every_event_day() -> None:
    segments = list(split_segments(BARS, ACTIONS))

    assert [(s.days[0], s.days[-1]) for s in segments] == [
        (DAYS[0], DAYS[29]),
        (DAYS[30], DAYS[59]),
        (DAYS[60], DAYS[99]),
    ]
    # Mỗi đoạn kèm toàn bộ lịch sử trước nó, để chỉ báo có đủ phiên khởi động.
    assert [len(s.bars) for s in segments] == [30, 60, 100]


def test_each_day_is_the_same_as_computing_it_alone() -> None:
    for segment in split_segments(BARS, ACTIONS):
        for day in (segment.days[0], segment.days[-1]):
            alone = adjust_series(BARS, ACTIONS, as_of=day)
            part = segment.bars[segment.bars["date"] <= pd.Timestamp(day)]

            pd.testing.assert_frame_equal(part, alone)


def test_an_event_after_t_changes_nothing_at_t() -> None:
    t = DAYS[45]

    with_future = list(split_segments(BARS, ACTIONS, days=[t]))
    without = list(split_segments(BARS, ACTIONS[:1], days=[t]))

    assert [s.days for s in with_future] == [(t,)]
    pd.testing.assert_frame_equal(with_future[0].bars, without[0].bars)


def test_only_segments_holding_a_requested_day_are_built() -> None:
    segments = list(split_segments(BARS, ACTIONS, days=[DAYS[70], DAYS[2], date(1999, 1, 1)]))

    assert [s.days for s in segments] == [(DAYS[2],), (DAYS[70],)]
