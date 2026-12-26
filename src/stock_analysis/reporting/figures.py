"""Hình của báo cáo backtest, dạng PNG, xem được khi không có mạng; và hình SVG của dashboard.

Mỗi khung có ba hình: biểu đồ độ tin cậy, kết quả theo cửa sổ và theo năm. Mỗi số trong hình
cũng có trong bảng của báo cáo. Màu theo một quy tắc: xanh là mô hình, xám là mốc so sánh.
"""

import io
from collections.abc import Mapping, Sequence
from datetime import date
from html import escape
from typing import Any

from matplotlib.axes import Axes
from matplotlib.figure import Figure
from matplotlib.ticker import MaxNLocator, PercentFormatter

_MODEL = "#257de0"
_REFERENCE = "#8a8a8a"
_TEXT = "#191919"
_SECONDARY = "#666666"
_GRID = "#e7e7e7"
_AXIS = "#c2c2c2"
_DPI = 130
# Cạnh bên trên mà tên nhóm vẫn đọc được khi để ngang.
_HORIZONTAL_LABELS = 8


def _png(figure: Figure) -> bytes:
    buffer = io.BytesIO()
    figure.savefig(buffer, format="png", dpi=_DPI, metadata={"Software": None})
    return buffer.getvalue()


def _style(axes: Axes) -> None:
    for side in ("top", "right"):
        axes.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        axes.spines[side].set_color(_AXIS)
    axes.tick_params(colors=_SECONDARY, labelsize=8, length=0)
    axes.grid(axis="y", color=_GRID, linewidth=0.8)
    axes.set_axisbelow(True)


def _title(axes: Axes, text: str) -> None:
    axes.set_title(text, loc="left", fontsize=10, color=_TEXT, pad=20)


def _reliability(horizon: str, bins: Sequence[Mapping[str, Any]]) -> bytes:
    figure = Figure(figsize=(5.4, 4.8), layout="constrained")
    axes = figure.subplots()
    _style(axes)
    axes.plot([0, 1], [0, 1], color=_SECONDARY, linewidth=1.5, linestyle=(0, (6, 4)))
    axes.text(0.98, 0.93, "khớp hoàn hảo", ha="right", fontsize=8, color=_SECONDARY)
    scores = [item["confidence"] for item in bins]
    rates = [item["accuracy"] for item in bins]
    axes.plot(
        scores,
        rates,
        color=_MODEL,
        linewidth=2,
        marker="o",
        markersize=8,
        markeredgecolor="white",
        markeredgewidth=1.5,
    )
    for item in bins:
        axes.annotate(
            f"n={item['n']}",
            (item["confidence"], item["accuracy"]),
            textcoords="offset points",
            xytext=(0, -15),
            ha="center",
            fontsize=7,
            color=_SECONDARY,
        )
    axes.set_xlim(0, 1)
    axes.set_ylim(0, 1)
    axes.xaxis.set_major_formatter(PercentFormatter(1.0, decimals=0))
    axes.yaxis.set_major_formatter(PercentFormatter(1.0, decimals=0))
    axes.set_xlabel("Điểm tin cậy của lớp được chọn", fontsize=8, color=_SECONDARY)
    axes.set_ylabel("Tỷ lệ đúng", fontsize=8, color=_SECONDARY)
    _title(axes, f"{horizon}: điểm tin cậy so với tỷ lệ đúng")
    return _png(figure)


def _pair(
    axes: Axes,
    names: Sequence[str],
    model: Sequence[float | None],
    reference: Sequence[float | None],
    labels: tuple[str, str],
    title: str,
) -> None:
    """Hai chấm cho mỗi nhóm, nối bằng một đoạn mảnh. Nhóm không tính được thì để trống."""
    _style(axes)
    positions = range(len(names))
    for position, first, second in zip(positions, model, reference, strict=True):
        if first is not None and second is not None:
            axes.plot([position, position], [first, second], color=_AXIS, linewidth=2, zorder=1)
    for values, color, label, size in (
        (reference, _REFERENCE, labels[1], 46),
        (model, _MODEL, labels[0], 64),
    ):
        found = [(p, v) for p, v in zip(positions, values, strict=True) if v is not None]
        axes.scatter(
            [p for p, _ in found],
            [v for _, v in found],
            s=size,
            color=color,
            edgecolors="white",
            linewidths=1.2,
            label=label,
            zorder=2,
        )
    for position, first in zip(positions, model, strict=True):
        if first is None:
            axes.annotate(
                "không tính được",
                (position, 0.04),
                xycoords=("data", "axes fraction"),
                rotation=90,
                ha="center",
                va="bottom",
                fontsize=6,
                color=_SECONDARY,
            )
    axes.set_xticks(list(positions), list(names))
    if len(names) > _HORIZONTAL_LABELS:
        axes.tick_params(axis="x", labelrotation=90)
    axes.set_xlim(-0.6, len(names) - 0.4)
    axes.margins(y=0.15)
    # Vạch chia ở số phần trăm chẵn, để nhãn làm tròn không lệch khỏi vạch.
    axes.yaxis.set_major_locator(MaxNLocator(steps=[1, 2, 5, 10]))
    axes.yaxis.set_major_formatter(PercentFormatter(1.0, decimals=0))
    _title(axes, title)
    axes.legend(
        loc="lower left",
        bbox_to_anchor=(0, 0.99),
        ncols=2,
        frameon=False,
        fontsize=8,
        labelcolor=_TEXT,
        handletextpad=0.3,
        borderaxespad=0,
    )


def _grouped(horizon: str, by: str, groups: Mapping[str, Mapping[str, Any]]) -> bytes:
    """Hai khung hình nhỏ, mỗi khung một thước đo: không dùng hai trục trên một hình."""
    names = list(groups)
    figure = Figure(figsize=(max(5.4, 0.42 * len(names) + 1.5), 6.2), layout="constrained")
    top, bottom = figure.subplots(2, 1)

    def best(group: Mapping[str, Any]) -> float | None:
        found = [value for value in group["baselines"].values() if value is not None]
        return max(found, default=None)

    _pair(
        top,
        names,
        [groups[name]["balanced_accuracy"] for name in names],
        [best(groups[name]) for name in names],
        ("mô hình", "baseline cao nhất của nhóm"),
        f"{horizon}, theo {by}: độ chính xác cân bằng",
    )
    _pair(
        bottom,
        names,
        [groups[name]["hit_rate"] for name in names],
        [groups[name]["base_rate"] for name in names],
        ("đúng hướng", "tỷ lệ nền"),
        f"{horizon}, theo {by}: tỷ lệ đúng hướng",
    )
    return _png(figure)


def _correlation_heatmap(
    horizon: str, ids: Sequence[str], matrix: Sequence[Sequence[Any]]
) -> bytes:
    """Tương quan giữa các phương pháp; ô không xác định (`None`) để trống."""
    figure = Figure(figsize=(5.4, 4.8), layout="constrained")
    axes = figure.subplots()
    values = [
        [float("nan") if value is None else float(value) for value in line] for line in matrix
    ]
    image = axes.imshow(values, vmin=-1, vmax=1, cmap="RdBu_r")
    axes.set_xticks(range(len(ids)), labels=list(ids), rotation=45, ha="right")
    axes.set_yticks(range(len(ids)), labels=list(ids))
    axes.tick_params(colors=_SECONDARY, labelsize=8, length=0)
    for row, line in enumerate(values):
        for column, value in enumerate(line):
            if value == value:  # không phải NaN
                axes.text(column, row, f"{value:.2f}", ha="center", va="center", fontsize=8)
    figure.colorbar(image, ax=axes, shrink=0.8)
    _title(axes, f"{horizon}: tương quan giữa các phương pháp")
    return _png(figure)


def ablation_figures(ablation: Mapping[str, Any]) -> dict[str, bytes]:
    """`{tên file: nội dung PNG}` của báo cáo ablation: một heatmap tương quan cho mỗi khung."""
    figures: dict[str, bytes] = {}
    for horizon, result in ablation["horizons"].items():
        found = result.get("correlation")
        if found and len(found["ids"]) > 1:
            figures[f"correlation_{horizon}.png"] = _correlation_heatmap(
                horizon, found["ids"], found["matrix"]
            )
    return figures


def sensitivity_figures(sensitivity: Mapping[str, Any]) -> dict[str, bytes]:
    """Heatmap chỉ số trong mẫu theo một hoặc hai tham số; lưới nhiều tham số hơn chỉ có bảng."""
    names = list(sensitivity["grid"])
    if len(names) > 2:
        return {}
    metric = sensitivity["metric"]
    columns = sensitivity["grid"][names[-1]]
    figures: dict[str, bytes] = {}
    for horizon, result in sensitivity["horizons"].items():
        found = [point["in_sample"][metric] for point in result["points"]]
        values = [float("nan") if value is None else float(value) for value in found]
        # Các điểm theo thứ tự tích Descartes: tham số cuối đổi nhanh nhất.
        lines = [values[i : i + len(columns)] for i in range(0, len(values), len(columns))]
        figure = Figure(figsize=(5.4, 4.2), layout="constrained")
        axes = figure.subplots()
        image = axes.imshow(lines, cmap="Blues", aspect="auto")
        axes.set_xticks(range(len(columns)), labels=[str(v) for v in columns])
        rows = sensitivity["grid"][names[0]] if len(names) == 2 else [""]
        axes.set_yticks(range(len(rows)), labels=[str(v) for v in rows])
        axes.set_xlabel(names[-1], fontsize=8, color=_SECONDARY)
        if len(names) == 2:
            axes.set_ylabel(names[0], fontsize=8, color=_SECONDARY)
        axes.tick_params(colors=_SECONDARY, labelsize=8, length=0)
        figure.colorbar(image, ax=axes, shrink=0.8)
        _title(axes, f"{horizon}: {metric} trong mẫu")
        figures[f"sensitivity_{horizon}.png"] = _png(figure)
    return figures


# --- SVG của dashboard ------------------------------------------------------------------------
# Ghép chữ thay vì dùng matplotlib: trang được dựng lúc xem nên phải nhanh. Mọi chữ đều được thoát
# ký tự, và hình không có script.

_WIDTH, _LEFT, _RIGHT, _TOP, _BOTTOM = 720, 90, 12, 14, 24
_RIGHT_COLOR, _WRONG_COLOR = "#1c8a4b", "#c23a3a"
_SERIES = ("#257de0", "#e08a25", "#8a4fd6", "#1c8a4b", "#c23a3a", "#0f8b8d", "#8a8a8a")
_LABEL_ROWS = ("UP", "SIDEWAYS", "DOWN")


def _svg(height: int, title: str, body: Sequence[str]) -> str:
    name = escape(title, quote=True)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {_WIDTH} {height}" role="img" '
        f'aria-label="{name}" font-family="sans-serif" font-size="11" fill="{_SECONDARY}">'
        f"<title>{name}</title>{''.join(body)}</svg>"
    )


def _positions(count: int) -> list[float]:
    """Vị trí ngang của từng mốc, trải đều; chỉ có một mốc thì đặt ở giữa."""
    span = _WIDTH - _LEFT - _RIGHT
    if count == 1:
        return [_LEFT + span / 2]
    return [_LEFT + span * index / (count - 1) for index in range(count)]


def _line(y: float, text: str) -> str:
    """Một vạch ngang có nhãn ở lề trái."""
    return (
        f'<line x1="{_LEFT}" y1="{y:.1f}" x2="{_WIDTH - _RIGHT}" y2="{y:.1f}" stroke="{_GRID}"/>'
        f'<text x="{_LEFT - 8}" y="{y + 4:.1f}" text-anchor="end">{escape(text)}</text>'
    )


def _ends(days: Sequence[date], height: int) -> list[str]:
    """Ngày đầu và ngày cuối dưới trục."""
    marks = [(_LEFT, "start", days[0])]
    if len(days) > 1:
        marks.append((_WIDTH - _RIGHT, "end", days[-1]))
    return [
        f'<text x="{x}" y="{height - 6}" text-anchor="{anchor}">{day.isoformat()}</text>'
        for x, anchor, day in marks
    ]


def history_svg(
    points: Sequence[tuple[date, str, str | None, bool | None]],
    *,
    names: Mapping[str, str],
    title: str,
) -> str:
    """Nhãn dự báo (chấm đặc) và kết quả thực (vòng tròn) của một mã, một khung, theo ngày.

    Mỗi điểm là (ngày, nhãn dự báo, nhãn thực, đúng hay sai). Chấm xanh là đúng, đỏ là sai, xám là
    chưa có kết quả tính điểm. `names` là tên hiển thị của ba nhãn.
    """
    if not points:
        return ""
    height = 130
    rows = {
        label: _TOP + 10 + number * (height - _TOP - _BOTTOM - 20) / 2
        for number, label in enumerate(_LABEL_ROWS)
    }
    body = [_line(y, names[label]) for label, y in rows.items()]
    for x, (_, label, actual, hit) in zip(_positions(len(points)), points, strict=True):
        if actual is not None:
            body.append(
                f'<circle cx="{x:.1f}" cy="{rows[actual]:.1f}" r="5" fill="none" stroke="{_TEXT}"/>'
            )
        color = _REFERENCE if hit is None else _RIGHT_COLOR if hit else _WRONG_COLOR
        body.append(f'<circle cx="{x:.1f}" cy="{rows[label]:.1f}" r="3" fill="{color}"/>')
    return _svg(height, title, [*body, *_ends([day for day, *_ in points], height)])


def weights_svg(
    cutoffs: Sequence[date], series: Mapping[str, Sequence[float | None]], *, title: str
) -> str:
    """Trọng số của từng phương pháp qua các mốc học. `None` là mốc chưa có phương pháp đó."""
    if not cutoffs:
        return ""
    top = max((value for values in series.values() for value in values if value), default=1.0)
    height = 200 + 16 * len(series)
    floor = 200 - _BOTTOM

    def y(value: float) -> float:
        return floor - (floor - _TOP) * value / top

    xs = _positions(len(cutoffs))
    body = [_line(y(share * top), f"{share * top:.2f}") for share in (0.0, 0.5, 1.0)]
    for number, (name, values) in enumerate(series.items()):
        color = _SERIES[number % len(_SERIES)]
        known = [(x, y(v)) for x, v in zip(xs, values, strict=True) if v is not None]
        path = " ".join(f"{x:.1f},{height_:.1f}" for x, height_ in known)
        body.append(f'<polyline points="{path}" fill="none" stroke="{color}" stroke-width="2"/>')
        body += [f'<circle cx="{x:.1f}" cy="{h:.1f}" r="3" fill="{color}"/>' for x, h in known]
        legend = 212 + 16 * number
        body.append(
            f'<rect x="{_LEFT}" y="{legend - 8}" width="10" height="10" fill="{color}"/>'
            f'<text x="{_LEFT + 16}" y="{legend + 1}">{escape(name)}</text>'
        )
    return _svg(height, title, [*body, *_ends(cutoffs, 200)])


def backtest_figures(horizons: Mapping[str, Mapping[str, Any]]) -> dict[str, bytes]:
    """`{tên file: nội dung PNG}` của các khung có dự báo được chấm."""
    figures: dict[str, bytes] = {}
    for horizon, result in horizons.items():
        if result["calibration"]:
            figures[f"reliability_{horizon}.png"] = _reliability(horizon, result["calibration"])
        if result["by_window"]:
            figures[f"windows_{horizon}.png"] = _grouped(horizon, "cửa sổ", result["by_window"])
        if result["by_year"]:
            figures[f"years_{horizon}.png"] = _grouped(horizon, "năm", result["by_year"])
    return figures
