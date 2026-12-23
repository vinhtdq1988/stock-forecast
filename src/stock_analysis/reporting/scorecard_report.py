"""Dựng bảng điểm (scorecard) thành chữ và dữ liệu cho HTML từ các snapshot đã lưu (FR-019).

Hàm thuần: không đọc cơ sở dữ liệu. Template HTML và bảng Markdown cùng dùng `ScorecardView`, nên
hai nơi không thể lệch nhau. Ô chưa đủ mẫu vẫn hiện giá trị và khoảng tin cậy nhưng **không có nhãn
tốt hay xấu**: `quality` luôn là `none` và `note` để trống.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from typing import Any, Literal

from stock_analysis.core.models import Language, ScorecardSnapshot
from stock_analysis.reporting.locales import Locales

Quality = Literal["good", "bad", "neutral", "none"]
KINDS = ("all", "symbol", "analyzer")
_MISSING = "—"
_SCOPE = "report.scorecard"


@dataclass(frozen=True)
class MetricView:
    """Một chỉ số của một ô, đã đổi thành chữ. `quality` là `none` khi chưa đủ mẫu."""

    key: str
    label: str
    value: str
    interval: str
    band: str
    position: str
    quality: Quality
    note: str

    @property
    def text(self) -> str:
        """Giá trị, khoảng tin cậy và nhận xét, nối thành một ô bảng."""
        parts = [self.value]
        if self.interval:
            parts.append(f"({self.interval})")
        if self.note:
            parts.append(f"· {self.note}")
        return " ".join(parts)


@dataclass(frozen=True)
class RowView:
    """Một ô của snapshot: khung, cửa sổ, phạm vi, số mẫu, trạng thái và các chỉ số."""

    kind: str
    scope: str
    scope_label: str
    horizon: str
    window: str
    window_label: str
    n: int
    n_effective: int | None
    status: str
    reason: str | None
    status_text: str
    metrics: tuple[MetricView, ...]


@dataclass(frozen=True)
class BaselineView:
    """Chênh lệch của một chỉ số so với từng baseline, ở cửa sổ lũy kế của một khung."""

    horizon: str
    metric: str
    items: tuple[tuple[str, str], ...]


@dataclass(frozen=True)
class SpecView:
    """Bảng điểm của một model spec: ghi chú về dải (nếu có), các hàng và chênh lệch baseline."""

    model_spec_version: str
    data_day: date
    backtest_run_id: str | None
    band_note: str | None
    rows: tuple[RowView, ...]
    baselines: tuple[BaselineView, ...]


@dataclass(frozen=True)
class ScorecardView:
    """Toàn bộ bảng điểm để hiển thị. `empty` có chữ khi chưa có dự báo đáo hạn nào."""

    lang: Language
    title: str
    empty: str | None
    specs: tuple[SpecView, ...]


def _number(value: float | None) -> str:
    return _MISSING if value is None else f"{value:.3f}"


def _signed(value: float | None) -> str:
    return _MISSING if value is None else f"{value:+.3f}"


def _range(pair: Sequence[float] | None) -> str:
    return "" if not pair else f"{pair[0]:.3f} – {pair[1]:.3f}"


def _metric(
    key: str, found: Mapping[str, Any], *, status: str, locales: Locales, lang: Language
) -> MetricView:
    """`found` là `{"value", "ci", ...}` của payload. Nhãn tốt/xấu chỉ khi ô đủ mẫu."""

    def text(name: str) -> str:
        return locales.lookup(lang, f"{_SCOPE}.{name}")

    graded = status == "ok"
    position = found.get("position", "none") if graded else "none"
    quality: Quality = found.get("quality", "none") if graded else "none"
    words = [text(f"position.{position}"), text(f"quality.{quality}")]
    return MetricView(
        key=key,
        label=text(f"metrics.{key}"),
        value=_number(found.get("value")),
        interval=_range(found.get("ci")),
        band=_range(found.get("band")),
        position=position,
        quality=quality,
        note=" · ".join(word for word in words if word),
    )


def _row(cell: Mapping[str, Any], *, locales: Locales, lang: Language) -> RowView:
    def text(name: str) -> str:
        return locales.lookup(lang, f"{_SCOPE}.{name}")

    window = str(cell["window"])
    status = str(cell["status"])
    reason = cell.get("reason")
    metrics = cell.get("metrics") or {}
    scope = str(cell["scope"])
    return RowView(
        kind=str(cell["kind"]),
        scope=scope,
        scope_label=text(f"scopes.{scope}") if scope == "all" else scope,
        horizon=str(cell["horizon"]),
        window=window,
        window_label=(
            text("window_all") if window == "all" else text("window_n").replace("{n}", window)
        ),
        n=int(cell["n"]),
        n_effective=cell.get("n_effective"),
        status=status,
        reason=reason,
        status_text=text(f"status.{'ok' if status == 'ok' else reason}"),
        metrics=tuple(
            _metric(key, found, status=status, locales=locales, lang=lang)
            for key, found in metrics.items()
        ),
    )


def _baselines(
    cells: Sequence[Mapping[str, Any]], *, locales: Locales, lang: Language
) -> tuple[BaselineView, ...]:
    found = []
    for cell in cells:
        if (cell["kind"], cell["window"]) != ("all", "all") or not cell.get("metrics"):
            continue
        for key, metric in cell["metrics"].items():
            differences = metric.get("baseline_diff")
            if not differences:
                continue
            items = []
            for name, difference in differences.items():
                interval = _range(difference.get("ci"))
                value = _signed(difference.get("diff"))
                label = locales.lookup(lang, f"{_SCOPE}.baselines.{name}")
                items.append((label, f"{value} ({interval})" if interval else value))
            found.append(
                BaselineView(
                    horizon=str(cell["horizon"]),
                    metric=locales.lookup(lang, f"{_SCOPE}.metrics.{key}"),
                    items=tuple(items),
                )
            )
    return tuple(found)


def _band_note(payload: Mapping[str, Any], *, locales: Locales, lang: Language) -> str | None:
    reasons = {
        cell.get("band_reason")
        for cell in payload["cells"]
        if cell.get("kind") == "all" and cell.get("band_reason")
    }
    reason = payload.get("band_reason") or next(iter(sorted(reasons)), None)
    return None if reason is None else locales.lookup(lang, f"{_SCOPE}.band_reasons.{reason}")


def scorecard_view(
    snapshots: Sequence[ScorecardSnapshot],
    locales: Locales,
    lang: Language,
    *,
    kind: str = "all",
    window: str | None = None,
    horizon: str | None = None,
) -> ScorecardView:
    """Bảng điểm của các snapshot (mỗi model spec một phần), chỉ các ô thuộc `kind`, `window` và
    `horizon` đã chọn. Chưa có snapshot nào thì `empty` có chữ “chưa có dự báo đáo hạn”."""
    title = locales.lookup(lang, f"{_SCOPE}.title")
    if not snapshots:
        return ScorecardView(lang, title, locales.lookup(lang, f"{_SCOPE}.empty"), ())
    specs = []
    for snapshot in snapshots:
        cells = snapshot.payload["cells"]
        chosen = [
            cell
            for cell in cells
            if cell["kind"] == kind
            and (window is None or cell["window"] == window)
            and (horizon is None or cell["horizon"] == horizon)
        ]
        specs.append(
            SpecView(
                model_spec_version=snapshot.model_spec_version,
                data_day=snapshot.data_day,
                backtest_run_id=snapshot.backtest_run_id,
                band_note=_band_note(snapshot.payload, locales=locales, lang=lang),
                rows=tuple(_row(cell, locales=locales, lang=lang) for cell in chosen),
                baselines=_baselines(
                    [cell for cell in cells if horizon is None or cell["horizon"] == horizon],
                    locales=locales,
                    lang=lang,
                ),
            )
        )
    return ScorecardView(lang, title, None, tuple(specs))


def _table(rows: Sequence[RowView], locales: Locales, lang: Language) -> list[str]:
    def text(name: str) -> str:
        return locales.lookup(lang, f"{_SCOPE}.columns.{name}")

    keys = list(dict.fromkeys(metric.key for row in rows for metric in row.metrics))
    labels = [locales.lookup(lang, f"{_SCOPE}.metrics.{key}") for key in keys]
    header = [
        text("horizon"),
        text("window"),
        text("scope"),
        text("n"),
        text("n_effective"),
        text("status"),
        *labels,
    ]
    lines = ["| " + " | ".join(header) + " |", "|" + " --- |" * len(header)]
    for row in rows:
        by_key = {metric.key: metric for metric in row.metrics}
        cells = [
            row.horizon,
            row.window_label,
            row.scope_label,
            str(row.n),
            _MISSING if row.n_effective is None else str(row.n_effective),
            row.status_text,
            *(by_key[key].text if key in by_key else _MISSING for key in keys),
        ]
        lines.append("| " + " | ".join(cells) + " |")
    return lines


def scorecard_markdown(view: ScorecardView, locales: Locales, *, level: int = 1) -> str:
    """Bảng Markdown của `view`; không có hàng nào thì chỉ có tiêu đề và câu “chưa có dự báo đáo
    hạn”. `level` là cấp của tiêu đề đầu (1 là `#`); các tiêu đề con thụt sâu hơn tương ứng."""
    lang = view.lang
    top, second, third = ("#" * (level + step) for step in range(3))
    lines = [f"{top} {view.title}", ""]
    if view.empty is not None:
        return "\n".join([*lines, view.empty, ""])
    spec_label = locales.lookup(lang, f"{_SCOPE}.spec")
    day_label = locales.lookup(lang, f"{_SCOPE}.data_day")
    for spec in view.specs:
        lines += [
            f"{second} {spec_label} `{spec.model_spec_version}` ({day_label} {spec.data_day})",
            "",
        ]
        if spec.band_note:
            lines += [f"_{spec.band_note}_", ""]
        if spec.rows:
            lines += [*_table(spec.rows, locales, lang), ""]
        if spec.baselines:
            lines += [f"{third} {locales.lookup(lang, f'{_SCOPE}.baselines_title')}", ""]
            for found in spec.baselines:
                joined = "; ".join(f"{name} {diff}" for name, diff in found.items)
                lines.append(f"- {found.horizon} · {found.metric}: {joined}")
            lines.append("")
    return "\n".join(lines)
