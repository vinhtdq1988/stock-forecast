"""Quy tắc về chuỗi giá: nhảy giá, khối lượng bằng 0 kéo dài, chưa đủ lịch sử."""

from collections.abc import Sequence
from datetime import date

import pandas as pd

from stock_analysis.core.quality import series as rules
from tests.helpers import bars as fake

START = date(2020, 1, 1)


def frame(closes: Sequence[float], volumes: Sequence[int] | None = None) -> pd.DataFrame:
    days = pd.bdate_range("2024-06-03", periods=len(closes))
    return pd.DataFrame(
        {
            "symbol": "VCB",
            "date": days,
            "close": [float(value) for value in closes],
            "volume": list(volumes) if volumes is not None else [100] * len(closes),
        }
    )


def jumps(bars: pd.DataFrame, events: Sequence[date] = ()) -> list:
    return rules.price_jumps(bars, band=0.07, tolerance=0.005, event_dates=events)


def test_a_jump_beyond_the_band_without_an_event_is_reported() -> None:
    # +7,4% còn trong biên độ cộng dung sai; −20% thì không.
    issues = jumps(frame([100.0, 107.4, 86.0]))

    assert [(i.date, i.rule, i.severity) for i in issues] == [
        (date(2024, 6, 5), "Q_PRICE_JUMP", "WARN")
    ]
    assert "sự kiện" in issues[0].message


def test_a_jump_on_an_event_day_is_not_reported() -> None:
    assert jumps(frame([100.0, 80.0]), events=[date(2024, 6, 4)]) == []


def test_an_event_in_a_gap_before_the_bar_also_explains_the_jump() -> None:
    bars = frame([100.0, 80.0])
    bars.loc[1, "date"] = pd.Timestamp("2024-06-07")

    assert jumps(bars, events=[date(2024, 6, 5)]) == []
    assert len(jumps(bars, events=[date(2024, 6, 3)])) == 1


def test_long_zero_volume_streak_is_reported_once_at_its_start() -> None:
    bars = frame([10.0] * 9, [5, 0, 0, 0, 0, 0, 0, 5, 0])

    issues = rules.zero_volume(bars, max_streak=5)

    assert [(i.date, i.rule, i.severity, i.value) for i in issues] == [
        (date(2024, 6, 4), "Q_ZERO_VOLUME", "WARN", "6")
    ]
    assert rules.zero_volume(bars, max_streak=6) == []


def test_generated_series_with_a_suspension_is_caught() -> None:
    generated = fake.zero_volume(30, streak=8).reset_index().assign(symbol="VCB")

    assert len(rules.zero_volume(generated, max_streak=5)) == 1


def test_short_history_is_marked_at_the_latest_day() -> None:
    bars = frame([10.0] * 4)

    issues = rules.insufficient_history(bars, min_sessions=5, history_start=START)

    assert [(i.symbol, i.date, i.rule, i.severity) for i in issues] == [
        ("VCB", date(2024, 6, 6), "Q_INSUFFICIENT", "INFO")
    ]
    assert rules.insufficient_history(bars, min_sessions=4, history_start=START) == []


def test_sessions_before_history_start_do_not_count() -> None:
    bars = frame([10.0] * 4)

    issues = rules.insufficient_history(bars, min_sessions=4, history_start=date(2024, 6, 4))

    assert [i.value for i in issues] == ["3"]
    assert rules.insufficient_history(bars.iloc[0:0], min_sessions=4, history_start=START) == []
