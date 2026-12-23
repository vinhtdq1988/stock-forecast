"""Bù giải thích cho dự báo đã lưu mà chưa có (FR-012, plan dòng 6).

Dự báo có từ trước lát giải thích, hoặc dự báo thiếu một ngôn ngữ, được bù bằng mẫu câu hiện tại
và đánh dấu `backfilled`. Bản đã có không bao giờ bị ghi đè: bảng `forecast_explanations` chỉ
thêm. Chạy lại không sinh bản trùng.
"""

import logging
from collections.abc import Sequence
from dataclasses import dataclass

from stock_analysis.config.schema import ExplanationConfig
from stock_analysis.core.explain import ExplainTemplates, explain
from stock_analysis.core.models import LANGUAGES, ForecastExplanation
from stock_analysis.core.ports import ForecastRepository

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class BackfillResult:
    """`forecasts_checked`: số dự báo đã xét; `forecasts_filled`: số dự báo được bù ít nhất một
    ngôn ngữ; `added`: số giải thích đã thêm."""

    forecasts_checked: int
    forecasts_filled: int
    added: int


def ensure_explanations(
    repository: ForecastRepository,
    templates: ExplainTemplates,
    settings: ExplanationConfig,
    *,
    symbols: Sequence[str] | None = None,
) -> BackfillResult:
    """Thêm giải thích còn thiếu cho dự báo của `symbols` (mặc định mọi mã)."""
    wanted = None if symbols is None else {symbol.upper() for symbol in symbols}
    forecasts = [
        forecast
        for forecast in repository.load_forecasts()
        if wanted is None or forecast.symbol in wanted
    ]
    have = {
        (item.forecast_id, item.lang)
        for item in repository.load_explanations([f.forecast_id or "" for f in forecasts])
    }
    created: list[ForecastExplanation] = []
    filled = 0
    for forecast in forecasts:
        forecast_id = forecast.forecast_id or ""
        missing = [lang for lang in LANGUAGES if (forecast_id, lang) not in have]
        if not missing:
            continue
        signals = repository.load_signals(signal_ids=list(forecast.signals_ref))
        created += [
            ForecastExplanation(
                forecast_id=forecast_id,
                lang=lang,
                text=explain(forecast, signals, templates, settings, lang),
                template_version=templates.version,
                backfilled=True,
            )
            for lang in missing
        ]
        filled += 1
    if created:
        repository.save_explanations(created)
        logger.info(
            "đã bù giải thích",
            extra={"event": "explain_backfilled", "added": len(created), "forecasts": filled},
        )
    return BackfillResult(len(forecasts), filled, len(created))
