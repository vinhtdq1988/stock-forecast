"""Trang lịch sử: dự báo thật của champion cạnh kết quả thực (spec 003, US5). Chỉ đọc."""

from dataclasses import asdict, dataclass
from datetime import date, timedelta
from typing import Any, Literal

from stock_analysis.config.schema import AppConfig
from stock_analysis.core.models import Forecast, ForecastOutcome, Language
from stock_analysis.core.ports import ReportRepository
from stock_analysis.reporting.disclaimer import add_to_json
from stock_analysis.web.views import NotFoundError, configured_symbols

# Khoảng xem khi người dùng chưa chọn ngày bắt đầu.
DEFAULT_DAYS = 90

HistoryStatus = Literal["pending", "ok", "suspect", "unevaluable"]


@dataclass(frozen=True)
class HistoryRow:
    """Một dự báo và kết quả của nó.

    `pending` là chưa đáo hạn hoặc chưa được chấm. Chỉ dòng `ok` mới có `hit`: kết quả nghi vấn
    không được tính là đúng hay sai. `score` là điểm của nhãn được chọn.
    """

    forecast_id: str
    symbol: str
    as_of_date: date
    horizon: str
    label: str
    score: float
    calibrated: bool
    model_spec_version: str | None
    status: HistoryStatus
    target_date: date | None
    actual: str | None
    period_return: float | None
    hit: bool | None


@dataclass(frozen=True)
class HistoryView:
    """`rows` là một trang, mới nhất trước; `points` là mọi dòng trong khoảng, cũ nhất trước."""

    symbols: tuple[str, ...]
    symbol: str | None
    start: date | None
    end: date | None
    page: int
    page_size: int
    rows: tuple[HistoryRow, ...]
    points: tuple[HistoryRow, ...]

    @property
    def total(self) -> int:
        return len(self.points)

    @property
    def pages(self) -> int:
        return max(1, -(-self.total // self.page_size))


def _row(forecast: Forecast, outcome: ForecastOutcome | None) -> HistoryRow:
    points = {"UP": forecast.p_up, "SIDEWAYS": forecast.p_side, "DOWN": forecast.p_down}
    return HistoryRow(
        forecast_id=forecast.forecast_id or "",
        symbol=forecast.symbol,
        as_of_date=forecast.as_of_date,
        horizon=forecast.horizon,
        label=forecast.label,
        score=points[forecast.label],
        calibrated=forecast.calibrated,
        model_spec_version=forecast.model_spec_version,
        status="pending" if outcome is None else outcome.status,
        target_date=None if outcome is None else outcome.target_date,
        actual=None if outcome is None else outcome.actual,
        period_return=None if outcome is None else outcome.period_return,
        hit=outcome.hit if outcome is not None and outcome.status == "ok" else None,
    )


def history_view(
    *,
    repository: ReportRepository,
    config: AppConfig,
    symbol: str | None = None,
    start: date | None = None,
    end: date | None = None,
    page: int = 1,
) -> HistoryView:
    """Lịch sử của `symbol` (`None` là mọi mã) từ `start` đến `end`, tính cả hai đầu.

    Mặc định `end` là phiên gần nhất có dự báo, `start` là `DEFAULT_DAYS` ngày trước đó. Mã ngoài
    danh sách cấu hình thì báo `NotFoundError`.
    """
    symbols, size = configured_symbols(config), config.delivery.dashboard.page_size
    if symbol is not None and symbol not in symbols:
        raise NotFoundError(f"Mã {symbol} không có trong danh sách theo dõi")
    forecasts = repository.scoring_forecasts(symbol=symbol)
    last = end or max((item.as_of_date for item in forecasts), default=None)
    first = start or (None if last is None else last - timedelta(days=DEFAULT_DAYS))
    chosen = [
        item
        for item in forecasts
        if first is not None and last is not None and first <= item.as_of_date <= last
    ]
    outcomes = {item.forecast_id: item for item in repository.load_outcomes()} if chosen else {}
    order = {name: number for number, name in enumerate(config.labels.horizons)}
    points = sorted(
        (_row(item, outcomes.get(item.forecast_id or "")) for item in chosen),
        key=lambda row: (row.as_of_date, row.symbol, order.get(row.horizon, len(order))),
    )
    newest = points[::-1]
    offset = (max(page, 1) - 1) * size
    return HistoryView(
        symbols=symbols,
        symbol=symbol,
        start=first,
        end=last,
        page=max(page, 1),
        page_size=size,
        rows=tuple(newest[offset : offset + size]),
        points=tuple(points),
    )


def history_payload(view: HistoryView, lang: Language) -> dict[str, Any]:
    return add_to_json(
        {
            "lang": lang,
            "start": view.start,
            "end": view.end,
            "page": view.page,
            "page_size": view.page_size,
            "total": view.total,
            "items": [asdict(row) for row in view.rows],
        }
    )
