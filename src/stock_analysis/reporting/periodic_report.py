"""Báo cáo tuần và gói xem xét tháng (FR-038).

Hàm thuần: nhận dữ liệu đã đọc sẵn, trả các mục (`PeriodicPage`). File Markdown và trang web của
dashboard cùng dựng từ các mục đó nên không thể lệch nhau. Đề xuất loại phương pháp chỉ
là chữ trong báo cáo; không nơi nào ở đây đổi cấu hình hay kho dữ liệu.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from typing import Any, Literal

import numpy as np

from stock_analysis.backtest.comparison import ShadowComparison
from stock_analysis.backtest.metrics_probability import (
    brier_rows,
    calibration_bins,
    expected_calibration_error,
)
from stock_analysis.backtest.training import CLASSES
from stock_analysis.core.learned import LearnedState, MonitorEvent, SafeModeEvent, StateStatus
from stock_analysis.core.models import (
    Alert,
    Experiment,
    Language,
    ScorecardSnapshot,
    ScoredForecast,
)
from stock_analysis.reporting.daily_report import RESUME_COMMAND, approve_command
from stock_analysis.reporting.disclaimer import add_to_markdown
from stock_analysis.reporting.locales import Locales
from stock_analysis.reporting.scorecard_report import RowView, scorecard_view

# Số lần tái học liên tiếp ở trọng số tối thiểu trước khi được đề xuất loại (plan.md).
REFITS_AT_FLOOR = 3
_TOLERANCE = 1e-9
_SCOPE = "report.periodic"
_MISSING = "—"

RemovalReason = Literal["proposed", "not_at_floor", "no_ablation", "not_shown"]


@dataclass(frozen=True)
class CalibrationRow:
    """Độ khớp giữa điểm đã ghi và tỷ lệ đúng thật, theo khung và loại điểm."""

    horizon: str
    calibrated: bool
    n: int
    ece: float | None
    brier: float


@dataclass(frozen=True)
class RemovalFinding:
    """Kết luận cho một phương pháp. `refits` là số lần tái học gần nhất, liên tiếp, mà trọng số ở
    mức tối thiểu tại mọi khung."""

    analyzer_id: str
    refits: int
    reason: RemovalReason


@dataclass(frozen=True)
class WeeklyData:
    """Dữ liệu của báo cáo tuần. `scored` là mọi dự báo thật đã đáo hạn tới `end`."""

    start: date
    end: date
    model_spec_version: str
    snapshot: ScorecardSnapshot | None
    scored: tuple[ScoredForecast, ...]
    states: tuple[LearnedState, ...]
    statuses: Mapping[str, StateStatus]
    alerts: tuple[Alert, ...]
    revisions: tuple[MonitorEvent, ...]
    safe_mode: tuple[SafeModeEvent, ...]
    comparisons: tuple[ShadowComparison, ...] = ()


@dataclass(frozen=True)
class ReviewData:
    """Dữ liệu của gói tháng. `pending` gồm (mã trạng thái, mốc học, số phiên đã chờ)."""

    month: str
    model_spec_version: str
    snapshot: ScorecardSnapshot | None
    states: tuple[LearnedState, ...]
    statuses: Mapping[str, StateStatus]
    removals: tuple[RemovalFinding, ...]
    ablation_run_id: str | None
    pending: tuple[tuple[str, date, int], ...]
    experiments: tuple[Experiment, ...]
    safe_mode: SafeModeEvent | None
    comparisons: tuple[ShadowComparison, ...] = ()


def calibration_rows(rows: Sequence[ScoredForecast]) -> list[CalibrationRow]:
    """ECE và Brier của dự báo thật. Điểm đã và chưa hiệu chỉnh không bao giờ gộp chung."""
    groups: dict[tuple[str, bool], list[ScoredForecast]] = {}
    for row in rows:
        if row.outcome.actual is not None:
            key = (row.forecast.horizon, row.forecast.calibrated)
            groups.setdefault(key, []).append(row)
    found = []
    for (horizon, calibrated), items in sorted(groups.items()):
        truth = np.array([CLASSES.index(i.outcome.actual) for i in items if i.outcome.actual])
        predicted = np.array([CLASSES.index(item.forecast.label) for item in items])
        points = np.array(
            [(i.forecast.p_up, i.forecast.p_side, i.forecast.p_down) for i in items], dtype=float
        )
        found.append(
            CalibrationRow(
                horizon=horizon,
                calibrated=calibrated,
                n=len(items),
                ece=expected_calibration_error(calibration_bins(truth, points, predicted)),
                brier=float(brier_rows(truth, points).mean()),
            )
        )
    return found


def by_cutoff(states: Sequence[LearnedState]) -> list[LearnedState]:
    """Mỗi mốc học một bản (bản ghi sau cùng), mốc cũ nhất trước."""
    latest = {state.cutoff: state for state in states}
    return [latest[cutoff] for cutoff in sorted(latest)]


def _at_floor(state: LearnedState, name: str, floor: float) -> bool:
    weights = [params.weights.get(name) for params in state.params.values()]
    return bool(weights) and all(w is not None and w <= floor + _TOLERANCE for w in weights)


def _shown_useless(ablation: Mapping[str, Any], name: str) -> bool:
    """Bỏ phương pháp không làm độ chính xác cân bằng giảm ở khung nào. Không tính được số thì
    không phải bằng chứng."""
    values = [
        horizon["drop"].get(name, {}).get("balanced_accuracy", {}).get("value")
        for horizon in ablation["horizons"].values()
    ]
    return bool(values) and all(value is not None and value <= 0 for value in values)


def removal_findings(
    states: Sequence[LearnedState], ablation: Mapping[str, Any] | None, *, floor: float
) -> tuple[RemovalFinding, ...]:
    """Kết luận cho mọi phương pháp của bản học mới nhất.

    Đề xuất loại khi đủ cả hai: trọng số ở `floor` trong `REFITS_AT_FLOOR` lần tái học gần nhất, và
    ablation cho thấy phương pháp không có ích.
    """
    refits = by_cutoff(states)
    if not refits:
        return ()
    names = sorted({name for params in refits[-1].params.values() for name in params.weights})
    found = []
    for name in names:
        count = 0
        for state in reversed(refits):
            if not _at_floor(state, name, floor):
                break
            count += 1
        reason: RemovalReason
        if count < REFITS_AT_FLOOR:
            reason = "not_at_floor"
        elif ablation is None:
            reason = "no_ablation"
        else:
            reason = "proposed" if _shown_useless(ablation, name) else "not_shown"
        found.append(RemovalFinding(name, count, reason))
    return tuple(found)


@dataclass(frozen=True)
class Table:
    """Một bảng chữ. Ô có thể chứa dấu ` quanh mã; trang web bỏ dấu này khi hiện."""

    header: tuple[str, ...]
    rows: tuple[tuple[str, ...], ...]

    def markdown(self) -> str:
        lines = [self.header, ("---",) * len(self.header), *self.rows]
        return "\n".join(f"| {' | '.join(line)} |" for line in lines)


@dataclass(frozen=True)
class Section:
    """Một mục của báo cáo. File Markdown và trang web dựng từ cùng các mục này.

    `empty` là câu thay thế khi không có cả bảng lẫn dòng nào.
    """

    title: str
    notes: tuple[str, ...] = ()
    table: Table | None = None
    lines: tuple[str, ...] = ()
    empty: str = ""

    def markdown(self) -> str:
        parts = [f"## {self.title}", *self.notes]
        if self.table is not None:
            parts.append(self.table.markdown())
        if self.lines:
            parts.append("\n".join(f"- {line}" for line in self.lines))
        if self.table is None and not self.lines:
            parts.append(self.empty)
        return "\n\n".join(part for part in parts if part)


@dataclass(frozen=True)
class PeriodicPage:
    """Nội dung của một báo cáo ở một ngôn ngữ, chưa có tuyên bố miễn trừ."""

    title: str
    intro: tuple[str, ...]
    sections: tuple[Section, ...]

    def markdown(self) -> str:
        parts = [f"# {self.title}", *self.intro, *(item.markdown() for item in self.sections)]
        return "\n\n".join(parts) + "\n"


def _table(header: Sequence[str], rows: Sequence[Sequence[str]]) -> Table | None:
    """Không có hàng nào thì không có bảng."""
    return Table(tuple(header), tuple(tuple(row) for row in rows)) if rows else None


class _Text:
    """Chuỗi của mục `report.periodic` ở một ngôn ngữ, và các phần hai báo cáo dùng chung."""

    def __init__(self, locales: Locales, lang: Language) -> None:
        self.locales, self.lang = locales, lang

    def t(self, key: str) -> str:
        return self.locales.lookup(self.lang, f"{_SCOPE}.{key}")

    def column(self, key: str) -> str:
        return self.locales.lookup(self.lang, f"report.scorecard.columns.{key}")

    def scorecard(self, snapshot: ScorecardSnapshot | None) -> Section:
        found = [] if snapshot is None else [snapshot]
        view = scorecard_view(found, self.locales, self.lang)
        if not view.specs:
            return Section(view.title, empty=view.empty or "")
        [spec] = view.specs
        labels = {metric.key: metric.label for row in spec.rows for metric in row.metrics}
        day = self.locales.lookup(self.lang, "report.scorecard.data_day")
        return Section(
            view.title,
            notes=(
                f"Model spec `{spec.model_spec_version}` ({day} {spec.data_day})",
                spec.band_note or "",
            ),
            table=_table(
                [
                    self.column("horizon"),
                    self.column("window"),
                    self.column("n"),
                    self.column("n_effective"),
                    self.column("status"),
                    *labels.values(),
                ],
                [
                    [
                        row.horizon,
                        row.window_label,
                        str(row.n),
                        _MISSING if row.n_effective is None else str(row.n_effective),
                        row.status_text,
                        *self._metrics(row, labels),
                    ]
                    for row in spec.rows
                ],
            ),
            lines=tuple(
                f"{found.horizon} · {found.metric}: "
                + "; ".join(f"{name} {diff}" for name, diff in found.items)
                for found in spec.baselines
            ),
            empty=self.locales.lookup(self.lang, "report.scorecard.empty"),
        )

    @staticmethod
    def _metrics(row: RowView, labels: Mapping[str, str]) -> list[str]:
        by_key = {metric.key: metric.text for metric in row.metrics}
        return [by_key.get(key, _MISSING) for key in labels]

    def methods(self, snapshot: ScorecardSnapshot | None) -> Table | None:
        if snapshot is None:
            return None
        view = scorecard_view([snapshot], self.locales, self.lang, kind="analyzer", window="all")
        rows = view.specs[0].rows
        labels = {metric.key: metric.label for row in rows for metric in row.metrics}
        return _table(
            [
                self.t("method"),
                self.column("horizon"),
                self.column("n"),
                self.column("status"),
                *labels.values(),
            ],
            [
                [
                    row.scope,
                    row.horizon,
                    str(row.n),
                    row.status_text,
                    *self._metrics(row, labels),
                ]
                for row in rows
            ],
        )

    def calibration(self, rows: Sequence[CalibrationRow]) -> Table | None:
        return _table(
            [self.column("horizon"), self.t("score_kind"), "n", "ECE", "Brier"],
            [
                [
                    row.horizon,
                    self.t("calibrated" if row.calibrated else "uncalibrated"),
                    str(row.n),
                    _MISSING if row.ece is None else f"{row.ece:.3f}",
                    f"{row.brier:.3f}",
                ]
                for row in rows
            ],
        )

    def weights(
        self, states: Sequence[LearnedState], statuses: Mapping[str, StateStatus]
    ) -> Section:
        table = _table(
            [self.t("cutoff"), self.t("state"), self.column("status"), self.t("weight_values")],
            [
                [
                    state.cutoff.isoformat(),
                    f"`{state.state_id}`",
                    self.t(f"state_status.{statuses.get(state.state_id, 'pending')}"),
                    "; ".join(
                        f"{horizon}: "
                        + ", ".join(f"{name} {w:.3f}" for name, w in sorted(params.weights.items()))
                        for horizon, params in sorted(state.params.items())
                    ),
                ]
                for state in by_cutoff(states)
            ],
        )
        return Section(self.t("weights"), table=table, empty=self.t("no_states"))

    def _compared(self, item: ShadowComparison) -> list[list[str]]:
        spec = f"`{item.model_spec_version}`"
        if not item.horizons:
            return [[spec, _MISSING, _MISSING, _MISSING, _MISSING, self.t("not_comparable")]]
        return [
            [
                spec,
                name,
                f"{found.sessions}/{item.min_sessions}",
                _MISSING if found.improvement is None else f"{found.improvement:+.4f}",
                _MISSING if found.ci is None else f"{found.ci[0]:+.4f} – {found.ci[1]:+.4f}",
                self.t("enough_sessions" if found.enough else "not_enough_sessions"),
            ]
            for name, found in item.horizons.items()
        ]

    def comparisons(self, items: Sequence[ShadowComparison]) -> Section:
        """Champion so với từng challenger. Khung dài luôn kèm lưu ý chỉ xác nhận “không hỏng”."""
        long = sorted({name for item in items for name in item.long_horizons})
        notes = [self.t("comparison_note")] if items else []
        if long:
            notes.append(self.t("comparison_long").replace("{names}", ", ".join(long)))
        columns = ("challenger", "horizon", "shadow_sessions", "improvement", "interval")
        return Section(
            self.t("comparison"),
            notes=tuple(notes),
            table=_table(
                [
                    *(self.column(key) if key == "horizon" else self.t(key) for key in columns),
                    self.column("status"),
                ],
                [row for item in items for row in self._compared(item)],
            ),
            empty=self.t("no_challengers"),
        )

    def revisions(self, events: Sequence[MonitorEvent]) -> Table | None:
        return _table(
            [self.t(key) for key in ("symbol", "revised_day", "old_price", "new_price")],
            [
                [
                    str(event.payload["symbol"]),
                    str(event.payload["date"]),
                    f"{event.payload['old']:,.0f}",
                    f"{event.payload['new']:,.0f}",
                ]
                for event in events
            ],
        )

    def removals(self, findings: Sequence[RemovalFinding]) -> Table | None:
        return _table(
            [self.t("method"), self.t("refits_at_floor"), self.t("conclusion")],
            [
                [item.analyzer_id, str(item.refits), self.t(f"removal_reasons.{item.reason}")]
                for item in findings
            ],
        )

    def alert(self, item: Alert) -> str:
        times = f" ×{item.occurrences}" if item.occurrences > 1 else ""
        state = self.t(f"alert_{item.status}")
        return f"`{item.kind}` ({item.subject}): {item.message}{times} — {state}"

    def safe_mode(self, event: SafeModeEvent) -> str:
        kind = self.t(f"safe_mode_{event.kind}")
        return f"{event.at:%Y-%m-%d %H:%M}: {kind} ({event.actor}). {event.reason}"

    def waiting(self, state_id: str, cutoff: date, waited: int) -> str:
        return (
            f"`{state_id}` ({self.t('cutoff')} {cutoff}), "
            f"{self.t('waited').replace('{count}', str(waited))}; "
            f"{self.t('approve')}: `{approve_command(state_id)}`"
        )


def weekly_page(data: WeeklyData, *, lang: Language, locales: Locales) -> PeriodicPage:
    """Nội dung báo cáo tuần ở ngôn ngữ `lang`."""
    text = _Text(locales, lang)
    methods = text.methods(data.snapshot)
    calibration = text.calibration(calibration_rows(data.scored))
    return PeriodicPage(
        title=f"{text.t('weekly_title')} {data.start} – {data.end}",
        intro=(f"Model spec: `{data.model_spec_version}`",),
        sections=(
            text.scorecard(data.snapshot),
            Section(
                text.t("methods"),
                notes=(text.t("methods_note"),) if methods else (),
                table=methods,
                empty=text.t("no_methods"),
            ),
            Section(
                text.t("calibration"),
                notes=(text.t("calibration_note"),) if calibration else (),
                table=calibration,
                empty=locales.lookup(lang, "report.scorecard.empty"),
            ),
            text.weights(data.states, data.statuses),
            text.comparisons(data.comparisons),
            Section(
                text.t("alerts"),
                lines=tuple(text.alert(item) for item in data.alerts),
                empty=text.t("none"),
            ),
            Section(
                text.t("revisions"), table=text.revisions(data.revisions), empty=text.t("none")
            ),
            Section(
                text.t("safe_mode_events"),
                lines=tuple(text.safe_mode(item) for item in data.safe_mode),
                empty=text.t("none"),
            ),
        ),
    )


def review_page(data: ReviewData, *, lang: Language, locales: Locales) -> PeriodicPage:
    """Nội dung gói xem xét tháng ở ngôn ngữ `lang`."""
    text = _Text(locales, lang)
    intro = [f"Model spec: `{data.model_spec_version}`"]
    if data.safe_mode is not None:
        intro.append(
            f"{text.t('safe_mode_since')} {data.safe_mode.effective_from}. "
            f"{data.safe_mode.reason}. {text.t('resume')}: `{RESUME_COMMAND}`"
        )
    source = (
        f"{text.t('ablation_source')} `{data.ablation_run_id}`."
        if data.ablation_run_id
        else text.t("no_ablation")
    )
    return PeriodicPage(
        title=f"{text.t('review_title')} {data.month}",
        intro=tuple(intro),
        sections=(
            Section(
                text.t("removals"),
                notes=(
                    text.t("removals_note").replace("{count}", str(REFITS_AT_FLOOR)),
                    source,
                ),
                table=text.removals(data.removals),
                empty=text.t("no_states"),
            ),
            Section(
                text.t("pending"),
                lines=tuple(text.waiting(*item) for item in data.pending),
                empty=text.t("none"),
            ),
            Section(
                text.t("experiments"),
                lines=tuple(
                    f"`{item.experiment_id}` ({item.registered_at.date()}): {item.hypothesis}"
                    for item in data.experiments
                ),
                empty=text.t("none"),
            ),
            text.weights(data.states, data.statuses),
            text.comparisons(data.comparisons),
            text.scorecard(data.snapshot),
        ),
    )


def render_weekly(data: WeeklyData, *, lang: Language, locales: Locales) -> str:
    """Báo cáo tuần ở ngôn ngữ `lang`, đã kèm tuyên bố miễn trừ song ngữ."""
    return add_to_markdown(weekly_page(data, lang=lang, locales=locales).markdown())


def render_review(data: ReviewData, *, lang: Language, locales: Locales) -> str:
    """Gói xem xét tháng ở ngôn ngữ `lang`, đã kèm tuyên bố miễn trừ song ngữ."""
    return add_to_markdown(review_page(data, lang=lang, locales=locales).markdown())
