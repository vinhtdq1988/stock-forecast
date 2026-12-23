"""Biểu đồ giá của một mã trong báo cáo hằng ngày (FR-013).

Hai bước tách riêng. `chart_data` là hàm thuần: chỉ dùng dữ liệu đến ngày `D` (giá gốc các phiên
≤ `D`, điều chỉnh bằng sự kiện có `ex_date` ≤ `D`), nên dữ liệu tại `D` không đổi khi có thêm dữ
liệu sau `D` (hiến pháp I). `render_chart` chỉ vẽ; muốn đổi thư viện vẽ thì chỉ sửa hàm này.
Kết quả nhúng được vào HTML (SVG) hoặc lưu thành file (SVG, PNG).
"""

import io
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from datetime import date

import matplotlib as mpl
import numpy as np
import pandas as pd
from matplotlib.axes import Axes
from matplotlib.figure import Figure

from stock_analysis.core.adjustment.series import adjust_series
from stock_analysis.core.models import CorporateAction
from stock_analysis.indicators.momentum_rsi import rsi
from stock_analysis.indicators.trend_moving_average import sma
from stock_analysis.indicators.volatility_bands import bollinger

# Cần đủ phiên để chỉ báo dài nhất có giá trị; ít hơn thì không vẽ.
MIN_SESSIONS = 60
MONTH_SESSIONS = 21
FAST, SLOW, BAND, BAND_K, RSI_N = 20, 50, 20, 2.0, 14
COLUMNS = ("date", "close", "volume", "ma_fast", "ma_slow", "bb_upper", "bb_lower", "rsi")

_PRICE = "#257de0"
_FAST = "#e08a25"
_SLOW = "#8a4fd6"
_BAND = "#9bbbe0"
_SUPPORT = "#1c8a4b"
_RESISTANCE = "#c23a3a"
_VOLUME = "#b5b5b5"
_TEXT = "#191919"
_SECONDARY = "#666666"
_GRID = "#e7e7e7"
_DPI = 110
_FIGSIZE = (7.2, 6.2)


@dataclass(frozen=True)
class ChartData:
    """Dữ liệu một biểu đồ. `frame` có các cột `COLUMNS`; `supports` và `resistances` là các mức
    giá (đã điều chỉnh) cần kẻ ngang."""

    as_of: date
    frame: pd.DataFrame
    supports: tuple[float, ...]
    resistances: tuple[float, ...]


@dataclass(frozen=True)
class RenderedChart:
    """Một biểu đồ đã vẽ, ở hai dạng."""

    svg: bytes
    png: bytes


def chart_data(
    bars: pd.DataFrame,
    actions: Collection[CorporateAction],
    *,
    as_of: date,
    months: int = 9,
    supports: Sequence[float] = (),
    resistances: Sequence[float] = (),
) -> ChartData | None:
    """Giá `months` tháng gần nhất đến `as_of`, cùng MA, Bollinger, khối lượng và RSI.

    `bars` là giá gốc (cột `date` và `open`, `high`, `low`, `close`, `volume`). Dưới
    `MIN_SESSIONS` phiên thì trả `None`: không có biểu đồ thay vì một hình trống.
    """
    adjusted = adjust_series(bars, actions, as_of=as_of)
    if len(adjusted) < MIN_SESSIONS:
        return None
    series = pd.DataFrame(
        {
            "date": adjusted["date"],
            "close": adjusted["close"],
            "volume": adjusted["volume"],
            "ma_fast": sma(adjusted, FAST)["sma"],
            "ma_slow": sma(adjusted, SLOW)["sma"],
            "rsi": rsi(adjusted, RSI_N)["rsi"],
        }
    )
    bands = bollinger(adjusted, BAND, BAND_K)
    series["bb_upper"] = bands["upper"]
    series["bb_lower"] = bands["lower"]
    shown = series.tail(months * MONTH_SESSIONS)[list(COLUMNS)].reset_index(drop=True)
    return ChartData(as_of, shown, tuple(supports), tuple(resistances))


def _style(axes: Axes) -> None:
    for side in ("top", "right"):
        axes.spines[side].set_visible(False)
    axes.tick_params(colors=_SECONDARY, labelsize=7, length=0)
    axes.grid(axis="y", color=_GRID, linewidth=0.7)
    axes.set_axisbelow(True)


def _draw(figure: Figure, data: ChartData, labels: Mapping[str, str], title: str) -> None:
    frame = data.frame
    days = frame["date"].to_numpy()
    price, volume, momentum = figure.subplots(
        3, 1, sharex=True, gridspec_kw={"height_ratios": [4, 1.3, 1.5]}
    )
    for axes in (price, volume, momentum):
        _style(axes)
    price.set_title(title, loc="left", fontsize=10, color=_TEXT)
    price.fill_between(
        days,
        frame["bb_lower"],
        frame["bb_upper"],
        color=_BAND,
        alpha=0.25,
        label=labels["bollinger"],
    )
    price.plot(days, frame["close"], color=_PRICE, linewidth=1.4, label=labels["price"])
    price.plot(days, frame["ma_fast"], color=_FAST, linewidth=1, label=f"MA{FAST}")
    price.plot(days, frame["ma_slow"], color=_SLOW, linewidth=1, label=f"MA{SLOW}")
    for index, level in enumerate(data.supports):
        price.axhline(
            level,
            color=_SUPPORT,
            linestyle="--",
            linewidth=0.9,
            label=labels["support"] if index == 0 else None,
        )
    for index, level in enumerate(data.resistances):
        price.axhline(
            level,
            color=_RESISTANCE,
            linestyle="--",
            linewidth=0.9,
            label=labels["resistance"] if index == 0 else None,
        )
    price.legend(loc="upper left", fontsize=7, frameon=False, ncols=3)
    volume.bar(days, frame["volume"], color=_VOLUME, width=1.0)
    volume.set_ylabel(labels["volume"], fontsize=7, color=_SECONDARY)
    momentum.plot(days, frame["rsi"], color=_PRICE, linewidth=1)
    for level in (30, 70):
        momentum.axhline(level, color=_SECONDARY, linestyle=":", linewidth=0.8)
    momentum.set_ylim(0, 100)
    momentum.set_ylabel("RSI", fontsize=7, color=_SECONDARY)


def render_chart(data: ChartData, labels: Mapping[str, str], *, title: str) -> RenderedChart:
    """Vẽ `data` thành SVG và PNG. `labels` có các khóa `price`, `bollinger`, `support`,
    `resistance`, `volume`. Cùng dữ liệu cho cùng byte: không ghi giờ hay mã ngẫu nhiên."""
    figure = Figure(figsize=_FIGSIZE, layout="constrained")
    _draw(figure, data, labels, title)
    with mpl.rc_context({"svg.fonttype": "none", "svg.hashsalt": "stock-analysis"}):
        svg, png = io.BytesIO(), io.BytesIO()
        figure.savefig(svg, format="svg", metadata={"Date": None})
        figure.savefig(png, format="png", dpi=_DPI, metadata={"Software": None})
    return RenderedChart(svg.getvalue(), png.getvalue())


def level_values(levels: Sequence[float], frame: pd.DataFrame) -> tuple[float, ...]:
    """Các mức giá nằm trong khoảng giá của biểu đồ (mức xa quá thì bỏ để không ép trục)."""
    low, high = float(np.nanmin(frame["close"])), float(np.nanmax(frame["close"]))
    margin = (high - low) * 0.5
    return tuple(level for level in levels if low - margin <= level <= high + margin)
