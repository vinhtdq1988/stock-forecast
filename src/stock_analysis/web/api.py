"""API chỉ đọc dưới `/api` (FR-015). Khung của từng endpoint ở `contracts/dashboard.md`.

Model phản hồi cấm trường lạ, nên payload lệch với hợp đồng thì lỗi ngay thay vì bị cắt âm thầm.
Việc kiểm quyền nằm ở `web/app.py`, chung cho mọi route.
"""

from collections.abc import Callable
from datetime import date, datetime
from typing import Annotated, Any

from fastapi import APIRouter, Query, Request
from pydantic import BaseModel, ConfigDict

from stock_analysis.core.models import Language
from stock_analysis.web import views
from stock_analysis.web.comparison import comparison_payload, comparison_view
from stock_analysis.web.context import DashboardContext
from stock_analysis.web.history import history_payload, history_view

API_PREFIX = "/api"


class Disclaimer(BaseModel):
    """Tuyên bố miễn trừ ở hai ngôn ngữ."""

    vi: str
    en: str


class Answer(BaseModel):
    """Phần chung của mọi phản hồi."""

    model_config = ConfigDict(extra="forbid")

    lang: Language
    disclaimer: Disclaimer


class HealthAnswer(Answer):
    """Tình trạng hệ thống, cùng số liệu với banner."""

    healthy: bool
    latest_data: date | None
    expected_session: date | None
    sessions_behind: int
    stale: bool
    missed_sessions: list[date]
    open_alerts: int
    pending_approvals: int


class SymbolItem(BaseModel):
    """Một mã đang theo dõi."""

    symbol: str
    last_bar: date | None
    suspended: bool


class SymbolsAnswer(Answer):
    """Các mã đang theo dõi."""

    session: date | None
    items: list[SymbolItem]


class ForecastItem(BaseModel):
    """Một dự báo thật, không kèm giải thích."""

    forecast_id: str | None
    symbol: str
    as_of_date: date
    horizon: str
    label: str
    p_up: float
    p_side: float
    p_down: float
    calibrated: bool
    uncertain: bool
    agreement: float | None
    model_spec_version: str | None


class ForecastsAnswer(Answer):
    """Một trang dự báo, mới nhất trước."""

    page: int
    page_size: int
    total: int
    items: list[ForecastItem]


class ForecastAnswer(Answer, ForecastItem):
    """Một dự báo kèm giải thích hai ngôn ngữ."""

    explanation: dict[str, str]


class SnapshotItem(BaseModel):
    """Bảng điểm mới nhất của một model spec."""

    model_spec_version: str
    data_day: date
    backtest_run_id: str | None
    payload: dict[str, Any]


class ScorecardAnswer(Answer):
    """Bảng điểm của mọi model spec."""

    items: list[SnapshotItem]


class SafeMode(BaseModel):
    """Lý do và thời điểm safe mode bắt đầu."""

    effective_from: date | None
    reason: str
    entered_at: datetime


class AlertItem(BaseModel):
    """Một cảnh báo đang mở."""

    kind: str
    subject: str
    message: str


class MonitorAnswer(Answer):
    """Safe mode, cảnh báo và phiên bị lỡ."""

    safe_mode: SafeMode | None
    alerts: list[AlertItem]
    missed_sessions: list[date]


class WeightChange(BaseModel):
    """Trọng số của một phương pháp trước và sau khi duyệt."""

    horizon: str
    analyzer_id: str
    before: float
    after: float
    change: float


class ApprovalItem(BaseModel):
    """Một trạng thái học đang chờ duyệt."""

    state_id: str
    cutoff: date
    created_at: datetime
    waiting_sessions: int
    weights: list[WeightChange]
    guards: list[dict[str, Any]]
    command: str


class ApprovalsAnswer(Answer):
    """Các trạng thái học đang chờ duyệt."""

    items: list[ApprovalItem]


class HistoryItem(BaseModel):
    """Một dự báo cạnh kết quả thực; `hit` chỉ có khi `status` là `ok`."""

    forecast_id: str
    symbol: str
    as_of_date: date
    horizon: str
    label: str
    score: float
    calibrated: bool
    model_spec_version: str | None
    status: str
    target_date: date | None
    actual: str | None
    period_return: float | None
    hit: bool | None


class HistoryAnswer(Answer):
    """Một trang lịch sử, mới nhất trước."""

    start: date | None
    end: date | None
    page: int
    page_size: int
    total: int
    items: list[HistoryItem]


class ComparedHorizon(BaseModel):
    """Mức cải thiện Brier của challenger ở một khung; số dương là tốt hơn champion."""

    horizon: str
    sessions: int
    pairs: int
    enough: bool
    improvement: float | None
    ci: tuple[float, float] | None
    p: float | None
    significant: bool
    block: int
    samples: int


class ComparisonItem(BaseModel):
    """Một challenger đang chạy; `horizons` rỗng khi không so được."""

    model_spec_version: str
    experiment_id: str
    after: date | None
    min_sessions: int
    margin: float
    horizons: list[ComparedHorizon]


class ComparisonAnswer(Answer):
    """Champion hiện tại và các challenger đang chạy."""

    champion_spec: str
    page: int
    page_size: int
    total: int
    items: list[ComparisonItem]


class ItemsAnswer(Answer):
    """Danh sách bản ghi trong sổ (thí nghiệm, lần backtest), giữ nguyên trường của bản ghi."""

    items: list[dict[str, Any]]


class BacktestAnswer(Answer):
    """Một lần backtest: mọi trường của bản ghi, cộng phần chung."""

    model_config = ConfigDict(extra="allow")


class DataStatusItem(BaseModel):
    """Tình trạng dữ liệu của một mã."""

    symbol: str
    last_bar: date | None
    quality_checked: bool
    adjusted: bool
    stale: bool


class DataStatusAnswer(Answer):
    """Tình trạng dữ liệu của mọi mã."""

    session: date | None
    items: list[DataStatusItem]


def create_router(context: DashboardContext, language: Callable[[Request], Language]) -> APIRouter:
    """Mọi endpoint của API; `language` cho ngôn ngữ của một yêu cầu."""
    router = APIRouter(prefix=API_PREFIX)
    config = context.config

    @router.get("/health", response_model=HealthAnswer)
    def health(request: Request) -> Any:
        with context.open_repository() as repository:
            return views.health_payload(context.banner(repository), language(request))

    @router.get("/symbols", response_model=SymbolsAnswer)
    def symbols(request: Request, session: date | None = None) -> Any:
        with context.open_repository() as repository:
            return views.symbols_payload(
                repository=repository, config=config, lang=language(request), session=session
            )

    @router.get("/forecasts", response_model=ForecastsAnswer)
    def forecasts(
        request: Request,
        symbol: str | None = None,
        session: date | None = None,
        page: Annotated[int, Query(ge=1)] = 1,
    ) -> Any:
        with context.open_repository() as repository:
            return views.forecasts_payload(
                repository=repository,
                config=config,
                lang=language(request),
                symbol=symbol,
                session=session,
                page=page,
            )

    # Đứng trước `/forecasts/{forecast_id}`, nếu không “latest” bị coi là mã dự báo.
    @router.get("/forecasts/latest", response_model=ForecastsAnswer)
    def latest_forecasts(request: Request, page: Annotated[int, Query(ge=1)] = 1) -> Any:
        with context.open_repository() as repository:
            return views.forecasts_payload(
                repository=repository,
                config=config,
                lang=language(request),
                session=views.latest_session(repository),
                page=page,
            )

    @router.get("/forecasts/{forecast_id}", response_model=ForecastAnswer)
    def forecast(request: Request, forecast_id: str) -> Any:
        with context.open_repository() as repository:
            return views.forecast_payload(
                repository=repository, forecast_id=forecast_id, lang=language(request)
            )

    @router.get("/scorecard", response_model=ScorecardAnswer)
    def scorecard(request: Request) -> Any:
        with context.open_repository() as repository:
            return views.scorecard_payload(repository=repository, lang=language(request))

    @router.get("/monitor", response_model=MonitorAnswer)
    def monitor(request: Request) -> Any:
        with context.open_repository() as repository:
            return views.monitor_payload(context.banner(repository), language(request))

    @router.get("/approvals", response_model=ApprovalsAnswer)
    def approvals(request: Request) -> Any:
        with context.open_repository() as repository:
            view = views.approvals_view(
                repository=repository,
                config=context.champion_config(repository),
                calendar=context.calendar,
                now=context.clock.now(),
                current_version=context.champion_version(repository),
            )
            return views.approvals_payload(view, language(request))

    @router.get("/history", response_model=HistoryAnswer)
    def history(
        request: Request,
        symbol: str | None = None,
        start: Annotated[date | None, Query(alias="from")] = None,
        end: Annotated[date | None, Query(alias="to")] = None,
        page: Annotated[int, Query(ge=1)] = 1,
    ) -> Any:
        with context.open_repository() as repository:
            view = history_view(
                repository=repository, config=config, symbol=symbol, start=start, end=end, page=page
            )
            return history_payload(view, language(request))

    @router.get("/comparison", response_model=ComparisonAnswer)
    def comparison(request: Request, page: Annotated[int, Query(ge=1)] = 1) -> Any:
        with context.open_repository() as repository:
            view = comparison_view(
                repository=repository,
                config=config,
                calendar=context.calendar,
                clock=context.clock,
                champion_spec=context.champion_version(repository),
            )
            return comparison_payload(
                view,
                language(request),
                page=page,
                page_size=config.delivery.dashboard.page_size,
            )

    @router.get("/experiments", response_model=ItemsAnswer)
    def experiments(request: Request) -> Any:
        with context.open_repository() as repository:
            return views.experiments_payload(repository=repository, lang=language(request))

    @router.get("/backtests", response_model=ItemsAnswer)
    def backtests(request: Request) -> Any:
        with context.open_repository() as repository:
            return views.backtests_payload(repository=repository, lang=language(request))

    @router.get("/backtests/{run_id}", response_model=BacktestAnswer)
    def backtest(request: Request, run_id: str) -> Any:
        with context.open_repository() as repository:
            return views.backtest_payload(
                repository=repository, run_id=run_id, lang=language(request)
            )

    @router.get("/data-status", response_model=DataStatusAnswer)
    def data_status(request: Request, session: date | None = None) -> Any:
        with context.open_repository() as repository:
            return views.data_status_payload(
                repository=repository,
                config=config,
                lang=language(request),
                now=context.clock.now(),
                session=session,
            )

    return router
