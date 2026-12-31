"""Báo cáo hằng ngày (FR-013): dữ liệu, dựng từ các port, và dựng chữ Markdown, HTML.

`build_daily_report` đọc cơ sở dữ liệu qua `ReportRepository` và trả `DailyReportData`, gồm toàn
bộ những gì báo cáo cần. Từ đó trở đi không còn truy cập cơ sở dữ liệu: template và mọi exporter
chỉ nhận `DailyReportData`, nên một báo cáo dựng lại từ cùng dữ liệu cho cùng chữ.
"""

import logging
from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any, Literal

import jinja2

from stock_analysis.config.schema import AppConfig
from stock_analysis.core.learned import (
    LearnedState,
    SafeModeEvent,
    active_state,
    safe_mode_at,
    state_statuses,
)
from stock_analysis.core.models import Forecast, Language, ScorecardSnapshot
from stock_analysis.core.ports import ReportRepository
from stock_analysis.reporting.disclaimer import add_to_html, add_to_markdown
from stock_analysis.reporting.locales import Locales
from stock_analysis.reporting.scorecard_report import scorecard_markdown, scorecard_view

logger = logging.getLogger(__name__)

Change = Literal["changed", "same", "new"]
Format = Literal["md", "html"]
_DAILY = "report.daily"
_NO_RECORD = "no_record"
RESUME_COMMAND = 'sa monitor resume --reason "..."'


@dataclass(frozen=True)
class ForecastRow:
    """Một dự báo của một mã ở một khung, kèm so sánh với phiên trước.

    `change` là `new` khi chưa có dự báo của phiên trước để so, `changed` khi nhãn khác phiên
    trước (`previous_label` là nhãn cũ), `same` khi giữ nguyên. `explanation` có cả hai ngôn ngữ
    (rỗng nếu dự báo chưa có giải thích).
    """

    symbol: str
    horizon: str
    label: str
    p_up: float
    p_side: float
    p_down: float
    agreement: float
    uncertain: bool
    calibrated: bool
    ref_close: float
    supports: tuple[float, ...]
    resistances: tuple[float, ...]
    change: Change
    previous_label: str | None
    explanation: Mapping[str, str]
    forecast_id: str

    @property
    def score(self) -> float:
        """Điểm của nhãn được chọn."""
        return {"UP": self.p_up, "SIDEWAYS": self.p_side, "DOWN": self.p_down}[self.label]


@dataclass(frozen=True)
class DataStatus:
    """Tình trạng dữ liệu của một mã: phiên giá mới nhất và hai bước kiểm tra đã xong chưa."""

    last_bar: date | None
    quality_checked: bool
    adjusted: bool
    stale: bool


@dataclass(frozen=True)
class SymbolSection:
    """Một mã có dự báo: các khung và tình trạng dữ liệu."""

    symbol: str
    forecasts: tuple[ForecastRow, ...]
    data: DataStatus


@dataclass(frozen=True)
class MissingSymbol:
    """Một mã không có dự báo cho phiên; `reason` trống khi không có dòng nhật ký nào."""

    symbol: str
    reason: str | None
    data: DataStatus


@dataclass(frozen=True)
class AlertRow:
    """Một cảnh báo đang mở."""

    kind: str
    subject: str
    message: str
    occurrences: int


@dataclass(frozen=True)
class LearningStatus:
    """Tự học lúc lập báo cáo: bản đang dùng (trống là trọng số khởi tạo), các bản chờ duyệt và
    lần bật safe mode chưa được thoát."""

    active: str | None
    cutoff: date | None
    pending: tuple[LearnedState, ...]
    safe_mode: SafeModeEvent | None


@dataclass(frozen=True)
class DailyReportData:
    """Mọi thứ của một báo cáo hằng ngày. `scorecard` là snapshot mới nhất của model spec đang
    dùng (rỗng nếu chưa có dự báo đáo hạn). `learning` trống khi tự học đang tắt."""

    session: date
    generated_at: datetime
    model_spec_version: str | None
    overview: tuple[ForecastRow, ...]
    symbols: tuple[SymbolSection, ...]
    missing: tuple[MissingSymbol, ...]
    scorecard: tuple[ScorecardSnapshot, ...]
    alerts: tuple[AlertRow, ...]
    horizons: tuple[str, ...] = field(default=())
    learning: LearningStatus | None = None


def approve_command(state_id: str) -> str:
    """Lệnh duyệt để người dùng chép; phần ghi chú để người dùng tự điền."""
    return f'sa state approve {state_id} --note "..."'


def learning_status(
    repository: ReportRepository,
    config: AppConfig,
    *,
    model_spec_version: str | None,
    as_of: date,
    now: datetime,
) -> LearningStatus | None:
    """Tình trạng tự học lúc `now` cho dự báo của ngày `as_of`; `None` khi tự học đang tắt."""
    if not config.learning.enabled:
        return None
    states = repository.load_learned_states(model_spec_version=model_spec_version)
    events = repository.load_state_events()
    statuses = state_statuses(events)
    used = None
    if model_spec_version is not None:
        used = active_state(
            states, events, at=now, as_of=as_of, model_spec_version=model_spec_version
        )
    entered = None
    if config.monitoring.safe_mode.enabled:
        # `date.max`: nêu cả lần bật chưa tới phiên áp dụng.
        entered = safe_mode_at(repository.load_safe_mode_events(), at=now, as_of=date.max)
    return LearningStatus(
        active=used.state_id if used else None,
        cutoff=used.cutoff if used else None,
        pending=tuple(item for item in states if statuses.get(item.state_id) == "pending"),
        safe_mode=entered,
    )


def _data_status(repository: ReportRepository, symbol: str, session: date) -> DataStatus:
    bars = repository.load_bars(symbol)
    last = None if bars.empty else bars["date"].max().date()
    return DataStatus(
        last_bar=last,
        quality_checked=bool(repository.list_runs(step="quality", symbol=symbol, status="ok")),
        adjusted=bool(repository.list_runs(step="adjust", symbol=symbol, status="ok")),
        stale=last is None or last < session,
    )


def _reason(repository: ReportRepository, symbol: str, session: date) -> str | None:
    """Lý do đã ghi cho mã ở phiên này: dòng phân tích không `ok` gần nhất."""
    rows = [
        row
        for row in repository.list_runs(step="analyze", symbol=symbol)
        if row.target_session == session and row.status != "ok" and row.message
    ]
    return rows[-1].message if rows else None


def forecast_row(
    forecast: Forecast,
    previous: Forecast | None,
    explanations: Mapping[str, Mapping[str, str]],
) -> ForecastRow:
    change: Change
    if previous is None:
        change = "new"
    else:
        change = "same" if previous.label == forecast.label else "changed"
    forecast_id = forecast.forecast_id or ""
    return ForecastRow(
        symbol=forecast.symbol,
        horizon=forecast.horizon,
        label=forecast.label,
        p_up=forecast.p_up,
        p_side=forecast.p_side,
        p_down=forecast.p_down,
        agreement=forecast.agreement,
        uncertain=forecast.uncertain,
        calibrated=forecast.calibrated,
        ref_close=forecast.ref_close,
        supports=forecast.key_levels.supports,
        resistances=forecast.key_levels.resistances,
        change=change,
        previous_label=None if previous is None else previous.label,
        explanation=dict(explanations.get(forecast_id, {})),
        forecast_id=forecast_id,
    )


def build_daily_report(
    *,
    repository: ReportRepository,
    config: AppConfig,
    session: date,
    generated_at: datetime,
) -> DailyReportData:
    """Dựng dữ liệu báo cáo của phiên `session` từ cơ sở dữ liệu.

    Chỉ dự báo thật đầu tiên của mỗi (mã, khung) được dùng. Khi trong phiên có dự báo của nhiều
    model spec thì lấy model spec của dự báo tạo muộn nhất; thống kê hai bên không gộp.
    """
    horizons = tuple(config.labels.horizons)
    today = repository.scoring_forecasts(as_of=session)
    spec = (
        max(today, key=lambda item: item.created_at or generated_at).model_spec_version
        if today
        else None
    )
    today = [item for item in today if item.model_spec_version == spec]
    history = repository.scoring_forecasts(model_spec_version=spec) if spec else []
    previous: dict[tuple[str, str], Forecast] = {}
    for item in sorted(history, key=lambda found: found.as_of_date):
        if item.as_of_date < session:
            previous[item.symbol, item.horizon] = item
    explanations: dict[str, dict[str, str]] = {}
    for entry in repository.load_explanations([item.forecast_id or "" for item in today]):
        explanations.setdefault(entry.forecast_id, {})[entry.lang] = entry.text

    by_symbol: dict[str, list[Forecast]] = {}
    for item in today:
        by_symbol.setdefault(item.symbol, []).append(item)
    order = {name: position for position, name in enumerate(horizons)}

    sections: list[SymbolSection] = []
    missing: list[MissingSymbol] = []
    overview: list[ForecastRow] = []
    for configured in config.universe.symbols:
        symbol = configured.symbol
        status = _data_status(repository, symbol, session)
        found = sorted(by_symbol.get(symbol, []), key=lambda item: order.get(item.horizon, 99))
        if not found:
            missing.append(MissingSymbol(symbol, _reason(repository, symbol, session), status))
            continue
        rows = tuple(
            forecast_row(item, previous.get((symbol, item.horizon)), explanations) for item in found
        )
        overview.extend(rows)
        sections.append(SymbolSection(symbol, rows, status))

    snapshots = repository.list_snapshots(model_spec_version=spec) if spec else []
    return DailyReportData(
        session=session,
        generated_at=generated_at,
        model_spec_version=spec,
        overview=tuple(overview),
        symbols=tuple(sections),
        missing=tuple(missing),
        scorecard=tuple(snapshots[-1:]),
        alerts=tuple(
            AlertRow(item.kind, item.subject, item.message, item.occurrences)
            for item in repository.list_alerts()
            # Báo cáo nói về champion; challenger lỗi chỉ hiện ở `sa alerts` và dashboard.
            if item.kind != "challenger_failed"
        ),
        horizons=horizons,
        learning=learning_status(
            repository, config, model_spec_version=spec, as_of=session, now=generated_at
        ),
    )


class _Context:
    """Hàm hỗ trợ cho template: chuỗi theo ngôn ngữ và định dạng số. Template không đọc cơ sở dữ
    liệu và không tự có chữ nào."""

    def __init__(self, locales: Locales, lang: Language) -> None:
        self.locales, self.lang = locales, lang

    def t(self, key: str) -> str:
        return self.locales.lookup(self.lang, f"{_DAILY}.{key}")

    def label(self, label: str) -> str:
        return self.locales.lookup(self.lang, f"explain.labels.{label}")

    def term(self, calibrated: bool) -> str:
        """“điểm tin cậy” khi chưa hiệu chỉnh; chỉ khi đã hiệu chỉnh mới được gọi là xác suất."""
        name = "probability" if calibrated else "confidence"
        return self.locales.lookup(self.lang, f"explain.score_term.{name}")

    def change(self, row: ForecastRow) -> str:
        text = self.t(f"change.{row.change}")
        if row.previous_label is None:
            return text
        return text.replace("{previous}", self.label(row.previous_label))

    def reason(self, reason: str | None) -> str:
        return self.t("missing_default") if reason is None else reason


def _escapes(name: str | None) -> bool:
    """Chỉ template HTML (`daily.html.j2`) được thoát ký tự đặc biệt."""
    return name is not None and ".html" in name


def _environment() -> jinja2.Environment:
    environment = jinja2.Environment(
        loader=jinja2.PackageLoader("stock_analysis.reporting", "templates"),
        autoescape=_escapes,
        undefined=jinja2.StrictUndefined,
        trim_blocks=True,
        lstrip_blocks=True,
        keep_trailing_newline=True,
    )
    environment.filters["pct"] = lambda value: f"{value:.0%}"
    environment.filters["price"] = lambda value: f"{value:,.0f}"
    environment.globals["approve_command"] = approve_command
    environment.globals["resume_command"] = RESUME_COMMAND
    return environment


def _score_term_calibrated(data: DailyReportData) -> bool:
    return bool(data.overview) and all(row.calibrated for row in data.overview)


def render_daily(
    data: DailyReportData,
    *,
    lang: Language,
    fmt: Format,
    locales: Locales,
    charts: Mapping[str, str] | None = None,
) -> str:
    """Báo cáo ở ngôn ngữ `lang` và dạng `fmt`, đã kèm tuyên bố miễn trừ song ngữ.

    `charts` là SVG của từng mã (chuỗi), nhúng thẳng vào trang HTML; mã không có biểu đồ thì
    hiện câu “không có biểu đồ”. Markdown không nhúng hình (hình nằm ở file riêng).
    """
    context = _Context(locales, lang)
    view = scorecard_view(data.scorecard, locales, lang)
    variables: dict[str, Any] = {
        "data": data,
        "c": context,
        "lang": lang,
        "term": context.term(_score_term_calibrated(data)),
        "scorecard": view,
        "scorecard_text": scorecard_markdown(view, locales, level=2),
        "charts": charts or {},
        "counts": Counter(row.change for row in data.overview),
    }
    text = _environment().get_template(f"daily.{fmt}.j2").render(**variables)
    return add_to_markdown(text) if fmt == "md" else add_to_html(text)
