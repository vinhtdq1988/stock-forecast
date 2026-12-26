"""Trang so champion với các challenger đang chạy (spec 003, US5). Chỉ đọc.

Số liệu lấy từ đúng hàm mà cổng promotion dùng, nên số phiên shadow trên trang không thể khác số mà
`sa promote` đếm.
"""

from dataclasses import asdict, dataclass
from typing import Any

from stock_analysis.backtest.comparison import ShadowComparison
from stock_analysis.config.schema import AppConfig
from stock_analysis.core.calendar import TradingCalendar
from stock_analysis.core.models import Language
from stock_analysis.core.ports import Clock
from stock_analysis.pipeline.ingest import latest_session
from stock_analysis.pipeline.promotion import PromotionRepository, open_comparisons
from stock_analysis.reporting.disclaimer import add_to_json


@dataclass(frozen=True)
class ComparisonView:
    """Một mục cho mỗi challenger đang mở, theo thứ tự thêm."""

    champion_spec: str
    items: tuple[ShadowComparison, ...]


def comparison_view(
    *,
    repository: PromotionRepository,
    config: AppConfig,
    calendar: TradingCalendar,
    clock: Clock,
    champion_spec: str,
) -> ComparisonView:
    return ComparisonView(
        champion_spec,
        open_comparisons(
            repository,
            champion_spec=champion_spec,
            config=config,
            session=latest_session(clock, calendar, config),
        ),
    )


def _item(found: ShadowComparison) -> dict[str, Any]:
    return {
        "model_spec_version": found.model_spec_version,
        "experiment_id": found.experiment_id,
        "after": found.after,
        "min_sessions": found.min_sessions,
        "margin": found.margin,
        "horizons": [{"horizon": name, **asdict(item)} for name, item in found.horizons.items()],
    }


def comparison_payload(
    view: ComparisonView, lang: Language, *, page: int, page_size: int
) -> dict[str, Any]:
    start = (page - 1) * page_size
    return add_to_json(
        {
            "lang": lang,
            "champion_spec": view.champion_spec,
            "page": page,
            "page_size": page_size,
            "total": len(view.items),
            "items": [_item(item) for item in view.items[start : start + page_size]],
        }
    )
