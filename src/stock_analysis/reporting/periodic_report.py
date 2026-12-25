"""Báo cáo tuần và gói xem xét tháng (FR-038).

Hàm thuần: nhận dữ liệu đã đọc sẵn, trả Markdown kèm tuyên bố miễn trừ. Đề xuất loại phương pháp chỉ
là chữ trong báo cáo; không nơi nào ở đây đổi cấu hình hay kho dữ liệu.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from typing import Any, Literal

import jinja2
import numpy as np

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
from stock_analysis.reporting.scorecard_report import scorecard_markdown, scorecard_view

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


def _table(header: Sequence[str], rows: Sequence[Sequence[str]]) -> str:
    """Bảng Markdown; không có hàng nào thì trả chuỗi rỗng."""
    if not rows:
        return ""
    lines = [header, ["---"] * len(header), *rows]
    return "\n".join(f"| {' | '.join(line)} |" for line in lines)


class _Text:
    """Chuỗi của mục `report.periodic` ở một ngôn ngữ, và các phần hai báo cáo dùng chung."""

    def __init__(self, locales: Locales, lang: Language) -> None:
        self.locales, self.lang = locales, lang

    def t(self, key: str) -> str:
        return self.locales.lookup(self.lang, f"{_SCOPE}.{key}")

    def column(self, key: str) -> str:
        return self.locales.lookup(self.lang, f"report.scorecard.columns.{key}")

    def scorecard(self, snapshot: ScorecardSnapshot | None) -> str:
        found = [] if snapshot is None else [snapshot]
        view = scorecard_view(found, self.locales, self.lang)
        return scorecard_markdown(view, self.locales, level=2)

    def methods(self, snapshot: ScorecardSnapshot | None) -> str:
        if snapshot is None:
            return ""
        view = scorecard_view([snapshot], self.locales, self.lang, kind="analyzer", window="all")
        rows = view.specs[0].rows
        if not rows:
            return ""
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
                    *(
                        next((m.text for m in row.metrics if m.key == key), _MISSING)
                        for key in labels
                    ),
                ]
                for row in rows
            ],
        )

    def calibration(self, rows: Sequence[CalibrationRow]) -> str:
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

    def weights(self, states: Sequence[LearnedState], statuses: Mapping[str, StateStatus]) -> str:
        return _table(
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

    def revisions(self, events: Sequence[MonitorEvent]) -> str:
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

    def removals(self, findings: Sequence[RemovalFinding]) -> str:
        return _table(
            [self.t("method"), self.t("refits_at_floor"), self.t("conclusion")],
            [
                [item.analyzer_id, str(item.refits), self.t(f"removal_reasons.{item.reason}")]
                for item in findings
            ],
        )

    def render(self, template: str, **variables: Any) -> str:
        environment = jinja2.Environment(
            loader=jinja2.PackageLoader("stock_analysis.reporting", "templates"),
            trim_blocks=True,
            lstrip_blocks=True,
            keep_trailing_newline=True,
            undefined=jinja2.StrictUndefined,
            autoescape=False,  # đầu ra là Markdown, không phải HTML
        )
        body = environment.get_template(template).render(
            t=self.t,
            approve_command=approve_command,
            resume_command=RESUME_COMMAND,
            **variables,
        )
        return add_to_markdown(body)


def render_weekly(data: WeeklyData, *, lang: Language, locales: Locales) -> str:
    """Báo cáo tuần ở ngôn ngữ `lang`, đã kèm tuyên bố miễn trừ song ngữ."""
    text = _Text(locales, lang)
    return text.render(
        "weekly_report.md.j2",
        data=data,
        scorecard=text.scorecard(data.snapshot),
        methods=text.methods(data.snapshot),
        calibration=text.calibration(calibration_rows(data.scored)),
        no_outcomes=locales.lookup(lang, "report.scorecard.empty"),
        weights=text.weights(data.states, data.statuses),
        revisions=text.revisions(data.revisions),
    )


def render_review(data: ReviewData, *, lang: Language, locales: Locales) -> str:
    """Gói xem xét tháng ở ngôn ngữ `lang`, đã kèm tuyên bố miễn trừ song ngữ."""
    text = _Text(locales, lang)
    return text.render(
        "review_pack.md.j2",
        data=data,
        refits_needed=REFITS_AT_FLOOR,
        removals=text.removals(data.removals),
        weights=text.weights(data.states, data.statuses),
        scorecard=text.scorecard(data.snapshot),
    )
