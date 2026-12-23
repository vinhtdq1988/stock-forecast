"""Trình bày dự báo cho màn hình và JSON: nhãn, điểm, vùng giá, đóng góp và lý do (F6.02).

Ba con số `p_up`, `p_side`, `p_down` chỉ là “điểm tin cậy”, chưa phải xác suất đã hiệu chỉnh,
nên không đâu ở đây gọi chúng là xác suất.
"""

from collections.abc import Iterable, Mapping
from typing import Any

from stock_analysis.core.models import Forecast, Language, Signal

LABEL_TEXT = {"UP": "TĂNG", "SIDEWAYS": "ĐI NGANG", "DOWN": "GIẢM"}
DIRECTION_TEXT = {1: "tăng", 0: "đi ngang", -1: "giảm"}


def _reasons(forecast: Forecast, signals: Mapping[str, Signal]) -> list[dict[str, Any]]:
    found = []
    for signal_id in forecast.signals_ref:
        signal = signals[signal_id]
        found += [
            {
                "analyzer_id": signal.analyzer_id,
                "code": reason.code,
                "text": reason.text,
                "values": reason.values,
            }
            for reason in signal.rationale
        ]
    return found


def forecast_item(
    forecast: Forecast,
    signals: Mapping[str, Signal],
    explanation: Mapping[Language, str] | None = None,
) -> dict[str, Any]:
    """Một dự báo cho `--json`. `signals` tra theo `signal_id`; `explanation` là giải thích theo
    ngôn ngữ (`vi`, `en`), có khi đã lưu cùng dự báo."""
    item: dict[str, Any] = {
        "symbol": forecast.symbol,
        "date": forecast.as_of_date.isoformat(),
        "horizon": forecast.horizon,
        "label": forecast.label,
        "uncertain": forecast.uncertain,
        "p_up": forecast.p_up,
        "p_side": forecast.p_side,
        "p_down": forecast.p_down,
        "confidence": forecast.confidence,
        "agreement": forecast.agreement,
        "ref_close": forecast.ref_close,
        "label_rule": forecast.label_rule.model_dump(mode="json"),
        "key_levels": {
            "supports": list(forecast.key_levels.supports),
            "resistances": list(forecast.key_levels.resistances),
        },
        "contributions": [item.model_dump(mode="json") for item in forecast.contributions],
        "reasons": _reasons(forecast, signals),
        "data_cutoff": forecast.data_cutoff.isoformat(),
        "live_eligible": forecast.live_eligible,
        "forecast_id": forecast.forecast_id,
        "model_spec_version": forecast.model_spec_version,
        "config_version": forecast.config_version,
    }
    if explanation is not None:
        item["explanation"] = dict(explanation)
    return item


def _prices(values: Iterable[float]) -> str:
    return ", ".join(f"{value:,.0f}" for value in values) or "không có"


def forecast_lines(
    forecast: Forecast,
    signals: Mapping[str, Signal],
    explanation: str | None = None,
    language: str = "vi",
) -> list[str]:
    """Các dòng cho màn hình, mỗi dự báo một khối. `explanation` là câu giải thích đã lưu của
    ngôn ngữ `language`; có thì in thêm một dòng."""
    label = LABEL_TEXT[forecast.label] + (" (không chắc chắn)" if forecast.uncertain else "")
    sessions = forecast.label_rule.horizon_sessions
    lines = [
        f"{forecast.symbol:<6} {forecast.as_of_date}  {forecast.horizon} ({sessions} phiên): "
        f"{label}",
        f"  điểm tin cậy: tăng {forecast.p_up:.2f} | đi ngang {forecast.p_side:.2f} | "
        f"giảm {forecast.p_down:.2f}; độ tin cậy {forecast.confidence:.2f}; "
        f"đồng thuận {forecast.agreement:.2f}",
        f"  hỗ trợ: {_prices(forecast.key_levels.supports)}; "
        f"kháng cự: {_prices(forecast.key_levels.resistances)}",
        "  đóng góp: "
        + "; ".join(
            f"{item.analyzer_id} {item.effective_contribution:.2f} "
            f"({DIRECTION_TEXT[item.direction]}, trọng số {item.weight:g})"
            for item in forecast.contributions
        ),
    ]
    lines += [f"  lý do [{r['analyzer_id']}]: {r['text']}" for r in _reasons(forecast, signals)]
    if explanation is not None:
        prefix = "giải thích" if language == "vi" else "explanation"
        lines.append(f"  {prefix}: {explanation}")
    return lines
