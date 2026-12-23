"""Biểu đồ giá của báo cáo: chỉ dùng dữ liệu đến ngày D, đủ lớp, xuất SVG và PNG."""

from datetime import date

import pandas as pd
import pytest

from stock_analysis.core.models import CorporateAction
from stock_analysis.reporting.price_chart import (
    COLUMNS,
    MIN_SESSIONS,
    chart_data,
    level_values,
    render_chart,
)
from tests.helpers.bars import rising

LABELS = {
    "price": "Giá đóng cửa",
    "bollinger": "Bollinger",
    "support": "Hỗ trợ",
    "resistance": "Kháng cự",
    "volume": "Khối lượng",
}


@pytest.fixture(scope="module")
def bars() -> pd.DataFrame:
    return rising(300).reset_index()


def day_at(bars: pd.DataFrame, position: int) -> date:
    return bars["date"].iloc[position].date()


def split(bars: pd.DataFrame, position: int) -> CorporateAction:
    return CorporateAction(
        symbol="MBB", ex_date=day_at(bars, position), type="split", ratio=1.0, source="manual"
    )


def test_data_at_d_does_not_change_when_data_after_d_is_added(bars: pd.DataFrame) -> None:
    as_of = day_at(bars, 250)
    only_until_d = bars[bars["date"] <= pd.Timestamp(as_of)]
    later_event = split(bars, 270)

    cut = chart_data(only_until_d, (), as_of=as_of, supports=[1.0], resistances=[2.0])
    full = chart_data(bars, (later_event,), as_of=as_of, supports=[1.0], resistances=[2.0])

    assert cut is not None
    assert full is not None
    pd.testing.assert_frame_equal(cut.frame, full.frame)
    assert full.frame["date"].iloc[-1] == pd.Timestamp(as_of)
    assert (cut.supports, cut.resistances) == ((1.0,), (2.0,))


def test_prices_are_adjusted_by_events_known_at_d_only(bars: pd.DataFrame) -> None:
    as_of = day_at(bars, 250)
    plain = chart_data(bars, (), as_of=as_of)
    known = chart_data(bars, (split(bars, 200),), as_of=as_of)

    assert plain is not None
    assert known is not None
    # Giá trước ngày giao dịch không hưởng quyền bị điều chỉnh; giá sau đó giữ nguyên.
    assert known.frame["close"].iloc[0] != pytest.approx(plain.frame["close"].iloc[0])
    assert known.frame["close"].iloc[-1] == pytest.approx(plain.frame["close"].iloc[-1])


def test_the_chart_has_price_averages_bands_volume_and_rsi(bars: pd.DataFrame) -> None:
    as_of = day_at(bars, 250)

    data = chart_data(bars, (), as_of=as_of, months=9)

    assert data is not None
    frame = data.frame
    assert list(frame.columns) == list(COLUMNS)
    assert len(frame) == 9 * 21
    closes = bars["close"].iloc[231:251]
    assert frame["ma_fast"].iloc[-1] == pytest.approx(closes.mean())
    assert (frame["bb_upper"] >= frame["ma_fast"]).all()
    assert (frame["ma_fast"] >= frame["bb_lower"]).all()
    assert frame["rsi"].between(0, 100).all()
    assert frame["volume"].iloc[-1] == bars["volume"].iloc[250]


@pytest.mark.parametrize(("months", "sessions"), [(6, 126), (12, 252)])
def test_the_length_follows_the_months_asked_for(
    bars: pd.DataFrame, months: int, sessions: int
) -> None:
    data = chart_data(bars, (), as_of=day_at(bars, 299), months=months)

    assert data is not None
    assert len(data.frame) == sessions


def test_too_little_history_gives_no_chart(bars: pd.DataFrame) -> None:
    short = bars.iloc[: MIN_SESSIONS - 1]

    assert chart_data(short, (), as_of=day_at(bars, MIN_SESSIONS - 2)) is None
    assert chart_data(bars.iloc[:0], (), as_of=day_at(bars, 10)) is None


def test_the_chart_is_drawn_as_svg_and_png_with_its_labels(bars: pd.DataFrame) -> None:
    data = chart_data(
        bars, (), as_of=day_at(bars, 250), supports=[20_000.0], resistances=[30_000.0]
    )
    assert data is not None

    drawn = render_chart(data, LABELS, title="MBB — 2020-12-10")

    assert drawn.svg.lstrip().startswith((b"<?xml", b"<svg"))
    text = drawn.svg.decode("utf-8")
    for label in ("Giá đóng cửa", "Hỗ trợ", "Kháng cự", "Khối lượng", "MA20", "MA50", "RSI"):
        assert label in text
    assert "MBB — 2020-12-10" in text
    assert drawn.png.startswith(b"\x89PNG")


def test_the_same_data_gives_the_same_bytes(bars: pd.DataFrame) -> None:
    data = chart_data(bars, (), as_of=day_at(bars, 250))
    assert data is not None

    first = render_chart(data, LABELS, title="MBB")
    second = render_chart(data, LABELS, title="MBB")

    assert first == second


def test_the_svg_loads_nothing_from_outside(bars: pd.DataFrame) -> None:
    data = chart_data(bars, (), as_of=day_at(bars, 250))
    assert data is not None

    text = render_chart(data, LABELS, title="MBB").svg.decode("utf-8")

    assert "href" not in text.replace('xlink:href="#', "")
    assert "<image" not in text
    assert "<script" not in text


def test_levels_far_from_the_price_range_are_dropped(bars: pd.DataFrame) -> None:
    data = chart_data(bars, (), as_of=day_at(bars, 250))
    assert data is not None
    close = float(data.frame["close"].iloc[-1])

    kept = level_values([close * 0.99, close * 1.01, close * 100, close / 100], data.frame)

    assert kept == (close * 0.99, close * 1.01)
