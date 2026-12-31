"""View-model của dashboard (FR-015…FR-019): dựng từ các port, **chỉ đọc**, không biết FastAPI.

Mỗi view là dữ liệu thuần; template và API chỉ việc hiện ra. View không tính lại số nào: dự báo,
giải thích và scorecard đều là thứ đã được lưu (hoặc `build_daily_report` đã dựng từ thứ đã lưu).
"""

import logging
from collections.abc import Callable, Mapping, Sequence
from dataclasses import asdict, dataclass, field
from datetime import date, datetime
from pathlib import Path
from typing import Any, Literal

from stock_analysis.backtest.learning import normalized
from stock_analysis.config.schema import AppConfig
from stock_analysis.core.calendar import TradingCalendar
from stock_analysis.core.challenger import open_challengers
from stock_analysis.core.errors import ConfigError
from stock_analysis.core.learned import LearnedState, active_state
from stock_analysis.core.models import Forecast, Language, ScorecardSnapshot, Signal
from stock_analysis.core.ports import (
    Clock,
    ExperimentRepository,
    LearnedStateRepository,
    ReportRepository,
)
from stock_analysis.pipeline.ingest import latest_session as latest_session_at
from stock_analysis.pipeline.monitor import waiting_approvals
from stock_analysis.pipeline.promotion import PromotionRepository, assess
from stock_analysis.pipeline.report import DAILY_DIR, FIGURES_DIR
from stock_analysis.reporting.daily_report import (
    DailyReportData,
    DataStatus,
    ForecastRow,
    MissingSymbol,
    approve_command,
    build_daily_report,
    forecast_row,
)
from stock_analysis.reporting.disclaimer import add_to_json
from stock_analysis.reporting.locales import Locales
from stock_analysis.reporting.scorecard_report import ScorecardView, scorecard_view
from stock_analysis.web.banner import Banner

logger = logging.getLogger(__name__)

# Hướng của nhãn dự báo, để tìm lý do ngược chiều.
_LABEL_DIRECTION = {"UP": 1, "SIDEWAYS": 0, "DOWN": -1}


class NotFoundError(LookupError):
    """Mã hoặc ngày không có trong danh sách cấu hình, hoặc chưa có dữ liệu để hiện."""


def configured_symbols(config: AppConfig) -> tuple[str, ...]:
    return tuple(item.symbol for item in config.universe.symbols)


def figure_path(reports_dir: Path, day: date, lang: Language, symbol: str) -> Path:
    """Đường dẫn file hình mà bước `report` đã vẽ sẵn cho `symbol` ở phiên `day`."""
    return reports_dir / DAILY_DIR / day.isoformat() / lang / FIGURES_DIR / f"{symbol}.svg"


def latest_session(repository: ReportRepository) -> date | None:
    """Phiên gần nhất có dự báo thật."""
    days = [item.as_of_date for item in repository.scoring_forecasts()]
    return max(days, default=None)


# --- tổng quan --------------------------------------------------------------------------------


# `good`: có khung tăng và không khung nào giảm; `bad`: ngược lại; `mixed`: các khung trái chiều;
# `neutral`: chỉ đi ngang; `unknown`: chưa có dự báo nào đủ chắc chắn.
Outlook = Literal["good", "bad", "mixed", "neutral", "unknown"]

# Số kỳ dự báo trước đó hiện trong mỗi ô của trang tổng quan.
RECENT_PERIODS = 5


@dataclass(frozen=True)
class OverviewView:
    """Ô của mọi mã × khung ở phiên `session` (`None` khi chưa có dự báo nào)."""

    session: date | None
    model_spec_version: str | None
    horizons: tuple[str, ...]
    symbols: tuple[str, ...]
    cells: tuple[ForecastRow, ...]
    missing: tuple[MissingSymbol, ...]
    # Đúng khi mọi ô là xác suất đã hiệu chỉnh; chưa hiệu chỉnh thì phải gọi là “điểm tin cậy”.
    calibrated: bool
    # Tên công ty trong cấu hình; mã chưa khai báo tên thì không có mặt ở đây.
    names: Mapping[str, str] = field(default_factory=dict)
    # Ô (mã, khung) lấy từ dự báo của phiên trước, kèm ngày của dự báo đó.
    inherited: Mapping[tuple[str, str], date] = field(default_factory=dict)
    # Hướng của từng phương pháp trong mỗi ô, theo thứ tự đã lưu cùng dự báo.
    methods: Mapping[tuple[str, str], tuple[tuple[str, int], ...]] = field(default_factory=dict)
    # Các kỳ trước dự báo đang hiện trong ô, mới nhất trước, tối đa `RECENT_PERIODS`.
    recent: Mapping[tuple[str, str], tuple[Forecast, ...]] = field(default_factory=dict)

    def outlook(self, symbol: str, *, with_uncertain: bool = False) -> Outlook:
        """Đánh giá mã theo xu thế của các khung. Mặc định không tính dự báo bất định;
        `with_uncertain` tính cả, chỉ để nói mã chưa rõ đang nghiêng về phía nào."""
        labels = {
            cell.label
            for cell in self.cells
            if cell.symbol == symbol and (with_uncertain or not cell.uncertain)
        }
        if {"UP", "DOWN"} <= labels:
            return "mixed"
        if "UP" in labels:
            return "good"
        if "DOWN" in labels:
            return "bad"
        return "neutral" if labels else "unknown"


def _still_open(
    forecasts: Sequence[Forecast], day: date, calendar: TradingCalendar
) -> dict[tuple[str, str], Forecast]:
    """Dự báo mới nhất trước `day` của mỗi (mã, khung), chỉ giữ dự báo **chưa đáo hạn** ở `day`."""
    latest: dict[tuple[str, str], Forecast] = {}
    for item in sorted(forecasts, key=lambda found: found.as_of_date):
        if item.as_of_date < day:
            latest[item.symbol, item.horizon] = item
    return {
        key: item
        for key, item in latest.items()
        if len(calendar.trading_days(item.as_of_date, day)) - 1 < item.label_rule.horizon_sessions
    }


def _recent(
    forecasts: Sequence[Forecast], shown: Mapping[tuple[str, str], Forecast], day: date
) -> dict[tuple[str, str], tuple[Forecast, ...]]:
    """Các kỳ trước dự báo đang hiện ở `shown`; ô không có dự báo thì lấy các kỳ trước `day`."""
    found: dict[tuple[str, str], list[Forecast]] = {}
    for item in sorted(forecasts, key=lambda found: found.as_of_date, reverse=True):
        key = (item.symbol, item.horizon)
        before = shown[key].as_of_date if key in shown else day
        if item.as_of_date < before and len(found.get(key, [])) < RECENT_PERIODS:
            found.setdefault(key, []).append(item)
    return {key: tuple(items) for key, items in found.items()}


def _report(
    repository: ReportRepository, config: AppConfig, day: date, now: datetime
) -> DailyReportData:
    return build_daily_report(repository=repository, config=config, session=day, generated_at=now)


def overview_view(
    *,
    repository: ReportRepository,
    config: AppConfig,
    calendar: TradingCalendar,
    now: datetime,
    session: date | None = None,
) -> OverviewView:
    """Ô thiếu ở phiên đang xem được lấp bằng dự báo gần nhất của cùng model spec, nếu dự báo đó
    chưa đáo hạn. Ô như vậy có mặt trong `inherited` để trang ghi rõ ngày."""
    day = session or latest_session(repository)
    horizons = tuple(config.labels.horizons)
    symbols = configured_symbols(config)
    names = {item.symbol: item.name for item in config.universe.symbols if item.name}
    if day is None:
        return OverviewView(None, None, horizons, symbols, (), (), False, names)
    data = _report(repository, config, day, now)
    spec = data.model_spec_version
    stored = repository.scoring_forecasts(model_spec_version=spec) if spec else []
    used = {(item.symbol, item.horizon): item for item in stored if item.as_of_date == day}
    inherited = {
        key: item
        for key, item in _still_open(stored, day, calendar).items()
        if key not in used and key[0] in symbols and key[1] in horizons
    }
    return OverviewView(
        session=day,
        model_spec_version=data.model_spec_version,
        horizons=data.horizons,
        symbols=symbols,
        cells=(*data.overview, *(forecast_row(item, None, {}) for item in inherited.values())),
        missing=data.missing,
        calibrated=bool(data.overview) and all(row.calibrated for row in data.overview),
        names=names,
        inherited={key: item.as_of_date for key, item in inherited.items()},
        methods={
            key: tuple((share.analyzer_id, int(share.direction)) for share in item.contributions)
            for key, item in (used | inherited).items()
        },
        recent=_recent(stored, used | inherited, day),
    )


# --- chi tiết một mã --------------------------------------------------------------------------


@dataclass(frozen=True)
class MethodShare:
    """Phần đóng góp của một phương pháp vào điểm của nhãn được chọn."""

    analyzer_id: str
    direction: int
    weight: float
    contribution: float


@dataclass(frozen=True)
class ForecastView:
    """Một khung của một mã: dự báo, giải thích, lý do ngược chiều và đóng góp từng phương pháp."""

    row: ForecastRow
    opposing: tuple[str, ...]
    methods: tuple[MethodShare, ...]


@dataclass(frozen=True)
class SymbolView:
    """`figure_url` là `None` khi bước `report` chưa vẽ hình (trang vẫn hiện, ghi “chưa có biểu
    đồ”)."""

    symbol: str
    session: date
    forecasts: tuple[ForecastView, ...]
    data: DataStatus
    missing_reason: str | None
    figure_url: str | None


def _opposing(forecast: Forecast, signals: Sequence[Signal], limit: int) -> tuple[str, ...]:
    """Lý do của các phương pháp đi ngược nhãn, mạnh nhất trước."""
    direction = _LABEL_DIRECTION[forecast.label]
    against = [
        signal
        for signal in signals
        if signal.rationale
        and signal.direction != 0
        and (direction == 0 or signal.direction == -direction)
    ]
    against.sort(key=lambda signal: signal.strength * signal.confidence, reverse=True)
    return tuple(signal.rationale[0].text for signal in against[:limit])


def symbol_view(
    *,
    repository: ReportRepository,
    config: AppConfig,
    now: datetime,
    symbol: str,
    session: date | None = None,
    lang: Language,
    reports_dir: Path | None = None,
) -> SymbolView:
    """Chi tiết của `symbol`. Mã ngoài danh sách cấu hình hoặc chưa có dự báo nào thì báo
    `NotFoundError`."""
    if symbol not in configured_symbols(config):
        raise NotFoundError(f"Mã {symbol} không có trong danh sách theo dõi")
    day = session or latest_session(repository)
    if day is None:
        raise NotFoundError("Chưa có dự báo nào")
    data = _report(repository, config, day, now)
    section = next((item for item in data.symbols if item.symbol == symbol), None)
    absent = next((item for item in data.missing if item.symbol == symbol), None)
    status = (
        section.data
        if section is not None
        else absent.data
        if absent is not None
        else DataStatus(None, False, False, True)
    )
    stored = {
        item.forecast_id: item
        for item in repository.scoring_forecasts(symbol=symbol, as_of=day)
        if item.forecast_id and item.model_spec_version == data.model_spec_version
    }
    views = []
    for row in () if section is None else section.forecasts:
        forecast = stored.get(row.forecast_id)
        signals = repository.load_signals(signal_ids=list(forecast.signals_ref)) if forecast else []
        contributions = () if forecast is None else forecast.contributions
        views.append(
            ForecastView(
                row=row,
                opposing=()
                if forecast is None
                else _opposing(forecast, signals, config.explanation.max_opposing),
                methods=tuple(
                    MethodShare(
                        item.analyzer_id,
                        int(item.direction),
                        item.weight,
                        item.effective_contribution,
                    )
                    for item in sorted(
                        contributions, key=lambda item: item.effective_contribution, reverse=True
                    )
                ),
            )
        )
    drawn = reports_dir is not None and figure_path(reports_dir, day, lang, symbol).is_file()
    return SymbolView(
        symbol=symbol,
        session=day,
        forecasts=tuple(views),
        data=status,
        missing_reason=None if absent is None else absent.reason,
        figure_url=f"/figures/{day.isoformat()}/{symbol}.svg" if drawn else None,
    )


# --- hiệu quả thực tế -------------------------------------------------------------------------


def latest_snapshots(snapshots: Sequence[ScorecardSnapshot]) -> list[ScorecardSnapshot]:
    """Snapshot mới nhất của mỗi model spec; `snapshots` theo ngày tăng dần."""
    latest = {snapshot.model_spec_version: snapshot for snapshot in snapshots}
    return sorted(latest.values(), key=lambda snapshot: snapshot.model_spec_version)


def performance_view(
    *, repository: ReportRepository, locales: Locales, lang: Language
) -> ScorecardView:
    """Scorecard từ snapshot mới nhất. Chưa có snapshot thì `empty` là “chưa có dự báo đáo hạn”;
    ô chưa đủ mẫu mang cờ riêng và không có nhãn tốt hay xấu."""
    return scorecard_view(latest_snapshots(repository.list_snapshots()), locales, lang)


# --- chờ duyệt --------------------------------------------------------------------------------


@dataclass(frozen=True)
class ApprovalView:
    """Các trạng thái học chờ duyệt. Khung của mỗi mục ở `contracts/dashboard.md`."""

    items: tuple[Mapping[str, Any], ...] = ()
    candidates: tuple["PromotionCandidate", ...] = ()

    @property
    def pending(self) -> int:
        return len(self.items)


@dataclass(frozen=True)
class PromotionCandidate:
    """Một challenger đã đạt mọi điều kiện trừ việc có người duyệt. `sessions` là số phiên shadow
    đã đếm của từng khung, `command` là lệnh để chép."""

    model_spec_version: str
    experiment_id: str
    sessions: Mapping[str, int]
    command: str


def promotion_candidates(
    *,
    repository: PromotionRepository,
    config: AppConfig,
    calendar: TradingCalendar,
    clock: Clock,
    champion_spec: str,
    overlay_version: Callable[[Mapping[str, Any]], str],
) -> tuple[PromotionCandidate, ...]:
    """Các challenger đang mở đã đủ điều kiện, xét bằng đúng cổng của `sa promote`.

    Challenger không xét được (file phủ hỏng, thí nghiệm đã đóng) thì không có trong danh sách.
    """
    session = latest_session_at(clock, calendar, config)
    found = []
    for item in open_challengers(
        repository.load_challengers(), repository.load_challenger_events()
    ):
        spec = item.model_spec_version
        try:
            result = assess(
                repository,
                spec,
                champion_spec=champion_spec,
                computed_spec=overlay_version(item.overlay),
                config=config,
                session=session,
                confirm=False,
                note="",
            )
        except ConfigError:
            logger.warning(
                "không xét được challenger %s",
                spec,
                exc_info=True,
                extra={"event": "assess_failed"},
            )
            continue
        conditions = {condition.name: condition for condition in result.conditions}
        missing = [name for name, value in conditions.items() if not value.passed]
        if result.blockers or missing != ["approver"]:
            continue
        shadow = conditions["shadow"].values["horizons"]
        found.append(
            PromotionCandidate(
                model_spec_version=spec,
                experiment_id=item.experiment_id,
                sessions={name: values["sessions"] for name, values in shadow.items()},
                command=f'sa promote --spec {spec} --confirm --note "..."',
            )
        )
    return tuple(found)


def _weight_changes(
    state: LearnedState, used: LearnedState | None, initial: Mapping[str, float]
) -> list[dict[str, Any]]:
    """Trọng số của bản chờ so với bản đang dùng, hoặc với cấu hình khi chưa có bản nào."""
    rows = []
    for horizon, params in state.params.items():
        inherited = used.params.get(horizon) if used else None
        old = inherited.weights if inherited else initial
        for name, after in sorted(params.weights.items()):
            before = old.get(name, 0.0)
            rows.append(
                {
                    "horizon": horizon,
                    "analyzer_id": name,
                    "before": before,
                    "after": after,
                    "change": after - before,
                }
            )
    return rows


def approvals_view(
    *,
    repository: LearnedStateRepository,
    config: AppConfig,
    calendar: TradingCalendar,
    now: datetime,
    current_version: str,
) -> ApprovalView:
    """Các bản chờ duyệt của model spec hiện hành; rỗng khi tự học đang tắt."""
    if not config.learning.enabled:
        return ApprovalView()
    states = repository.load_learned_states(model_spec_version=current_version)
    events = repository.load_state_events()
    waiting = waiting_approvals(states, events, now=now, calendar=calendar)
    used = active_state(
        states, events, at=now, as_of=now.date(), model_spec_version=current_version
    )
    initial = normalized({item.id: item.weight for item in config.analyzers if item.enabled})
    return ApprovalView(
        tuple(
            {
                "state_id": state.state_id,
                "cutoff": state.cutoff,
                "created_at": state.created_at,
                "waiting_sessions": waiting[state.state_id],
                "weights": _weight_changes(state, used, initial),
                "guards": [item.model_dump() for item in state.guards],
                "command": approve_command(state.state_id),
            }
            for state in states
            if state.state_id in waiting
        )
    )


# --- payload của API --------------------------------------------------------------------------


def _wrap(lang: Language, body: Mapping[str, Any]) -> dict[str, Any]:
    """Mọi phản hồi API có `lang` và tuyên bố miễn trừ song ngữ."""
    return add_to_json({"lang": lang, **body})


def health_payload(banner: Banner, lang: Language) -> dict[str, Any]:
    return _wrap(
        lang,
        {
            "healthy": banner.healthy,
            "latest_data": banner.latest_data,
            "expected_session": banner.expected_session,
            "sessions_behind": banner.sessions_behind,
            "stale": banner.stale,
            "missed_sessions": list(banner.missed),
            "open_alerts": len(banner.alerts),
            "pending_approvals": banner.pending_approvals,
        },
    )


def symbols_payload(
    *, repository: ReportRepository, config: AppConfig, lang: Language, session: date | None
) -> dict[str, Any]:
    day = session or latest_session(repository)
    items = []
    for entry in config.universe.symbols:
        bars = repository.load_bars(entry.symbol)
        items.append(
            {
                "symbol": entry.symbol,
                "last_bar": None if bars.empty else bars["date"].max().date(),
                "suspended": entry.suspended_from is not None,
            }
        )
    return _wrap(lang, {"session": day, "items": items})


def _forecast_item(forecast: Forecast) -> dict[str, Any]:
    return {
        "forecast_id": forecast.forecast_id,
        "symbol": forecast.symbol,
        "as_of_date": forecast.as_of_date,
        "horizon": forecast.horizon,
        "label": forecast.label,
        "p_up": forecast.p_up,
        "p_side": forecast.p_side,
        "p_down": forecast.p_down,
        "calibrated": forecast.calibrated,
        "uncertain": forecast.uncertain,
        "agreement": forecast.agreement,
        "model_spec_version": forecast.model_spec_version,
    }


def forecasts_payload(
    *,
    repository: ReportRepository,
    config: AppConfig,
    lang: Language,
    symbol: str | None = None,
    session: date | None = None,
    page: int = 1,
) -> dict[str, Any]:
    """Dự báo thật, mới nhất trước, chia trang theo `delivery.dashboard.page_size`."""
    if symbol is not None and symbol not in configured_symbols(config):
        raise NotFoundError(f"Mã {symbol} không có trong danh sách theo dõi")
    found = sorted(
        repository.scoring_forecasts(symbol=symbol, as_of=session),
        key=lambda item: (item.as_of_date, item.symbol, item.horizon),
        reverse=True,
    )
    size = config.delivery.dashboard.page_size
    start = (max(page, 1) - 1) * size
    return _wrap(
        lang,
        {
            "page": max(page, 1),
            "page_size": size,
            "total": len(found),
            "items": [_forecast_item(item) for item in found[start : start + size]],
        },
    )


def forecast_payload(
    *, repository: ReportRepository, forecast_id: str, lang: Language
) -> dict[str, Any]:
    found = repository.load_forecasts(forecast_id=forecast_id)
    if not found:
        raise NotFoundError(f"Không có dự báo {forecast_id}")
    explanations = {item.lang: item.text for item in repository.load_explanations([forecast_id])}
    return _wrap(lang, {**_forecast_item(found[0]), "explanation": explanations})


def scorecard_payload(*, repository: ReportRepository, lang: Language) -> dict[str, Any]:
    return _wrap(
        lang,
        {
            "items": [
                {
                    "model_spec_version": snapshot.model_spec_version,
                    "data_day": snapshot.data_day,
                    "backtest_run_id": snapshot.backtest_run_id,
                    "payload": snapshot.payload,
                }
                for snapshot in latest_snapshots(repository.list_snapshots())
            ]
        },
    )


def monitor_payload(banner: Banner, lang: Language) -> dict[str, Any]:
    """`safe_mode` là `null` khi không ở safe mode."""
    entered = banner.safe_mode
    return _wrap(
        lang,
        {
            "safe_mode": None
            if entered is None
            else {
                "effective_from": entered.effective_from,
                "reason": entered.reason,
                "entered_at": entered.at,
            },
            "alerts": [asdict(alert) for alert in banner.alerts],
            "missed_sessions": list(banner.missed),
        },
    )


def approvals_payload(view: ApprovalView, lang: Language) -> dict[str, Any]:
    return _wrap(lang, {"items": [dict(item) for item in view.items]})


def experiments_payload(*, repository: ExperimentRepository, lang: Language) -> dict[str, Any]:
    return _wrap(
        lang,
        {"items": [item.model_dump(mode="json") for item in repository.list_experiments()]},
    )


def backtests_payload(*, repository: ExperimentRepository, lang: Language) -> dict[str, Any]:
    return _wrap(
        lang,
        {"items": [item.model_dump(mode="json") for item in repository.list_backtest_runs()]},
    )


def backtest_payload(
    *, repository: ExperimentRepository, run_id: str, lang: Language
) -> dict[str, Any]:
    found = repository.get_backtest_run(run_id)
    if found is None:
        raise NotFoundError(f"Không có lần backtest {run_id}")
    return _wrap(lang, found.model_dump(mode="json"))


def data_status_payload(
    *,
    repository: ReportRepository,
    config: AppConfig,
    lang: Language,
    now: datetime,
    session: date | None,
) -> dict[str, Any]:
    day = session or latest_session(repository)
    if day is None:
        return _wrap(lang, {"session": None, "items": []})
    data = _report(repository, config, day, now)
    sections = [(item.symbol, item.data) for item in data.symbols]
    sections += [(item.symbol, item.data) for item in data.missing]
    return _wrap(
        lang,
        {
            "session": day,
            "items": [{"symbol": name, **asdict(status)} for name, status in sorted(sections)],
        },
    )
