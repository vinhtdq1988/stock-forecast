"""Giải thích dự báo bằng câu văn, hai ngôn ngữ (FR-012, F6.05).

Hàm thuần: nhận mẫu câu làm tham số, không đọc file, không biết `reporting/` hay adapter. Câu mở
đầu chỉ lấy từ nhãn của dự báo nên không thể nói ngược với xu thế. Các lý do được chọn theo đóng
góp của phương pháp sinh ra chúng; số lượng lấy từ `ExplanationConfig`.
"""

import logging
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from stock_analysis.config.schema import ExplanationConfig
from stock_analysis.core.models import Direction, Forecast, Language, Reason, Signal

logger = logging.getLogger(__name__)

_LABEL_DIRECTION: dict[str, Direction] = {"UP": 1, "SIDEWAYS": 0, "DOWN": -1}


@dataclass(frozen=True)
class ExplainTemplates:
    """Mẫu câu đã nạp.

    `texts` là mục `explain` của từng ngôn ngữ; `reason_directions` cho biết mỗi mã lý do nghiêng
    về hướng nào (lấy từ `REASON_CODES` của các phương pháp); `version` là mã của bộ mẫu, lưu
    cùng giải thích để biết bản nào được sinh bằng mẫu nào.
    """

    version: str
    texts: Mapping[Language, Mapping[str, Any]]
    reason_directions: Mapping[str, Direction] = field(default_factory=dict)


@dataclass(frozen=True)
class _Candidate:
    """Một lý do cùng hướng của nó và đóng góp của phương pháp sinh ra nó."""

    reason: Reason
    direction: Direction
    contribution: float
    order: int


def score_term(templates: ExplainTemplates, lang: Language, *, calibrated: bool) -> str:
    """Từ gọi con số của lớp được chọn: “điểm tin cậy” khi chưa hiệu chỉnh, “xác suất” khi đã."""
    terms: Mapping[str, str] = templates.texts[lang]["score_term"]
    return terms["probability" if calibrated else "confidence"]


def explain(
    forecast: Forecast,
    signals: Sequence[Signal],
    templates: ExplainTemplates,
    settings: ExplanationConfig,
    lang: Language,
) -> str:
    """Giải thích một dự báo bằng một đoạn văn: mở đầu, lý do, “tuy nhiên”, vùng giá, ghi chú.

    `signals` có thể gồm cả tín hiệu của khung hoặc mã khác; chỉ tín hiệu cùng mã, cùng ngày và
    cùng khung với dự báo được dùng. Ngôn ngữ lạ báo `KeyError`.
    """
    text = templates.texts[lang]
    label = forecast.label
    score = {"UP": forecast.p_up, "SIDEWAYS": forecast.p_side, "DOWN": forecast.p_down}[label]
    sentences = [
        text["opening"].format(
            symbol=forecast.symbol,
            sessions=forecast.label_rule.horizon_sessions,
            label=text["labels"][label],
            score_term=score_term(templates, lang, calibrated=forecast.calibrated),
            score=score,
            agreement=forecast.agreement,
        )
    ]

    same, opposing = _split(forecast, _candidates(forecast, signals, templates))
    for chosen, limit, key in (
        (same, settings.max_same_direction, "reasons_intro"),
        (opposing, settings.max_opposing, "opposing"),
    ):
        if chosen[:limit]:
            reasons = "; ".join(_reason_text(item.reason, text) for item in chosen[:limit])
            sentences.append(text[key].format(reasons=reasons))

    if forecast.regime is not None:
        sentences.append(text["regime"].format(name=text["regimes"][forecast.regime]))
    zone = _price_zone(forecast, text)
    if zone:
        sentences.append(zone)
    # Ở safe mode mọi dự báo đều mang cờ bất định, dù các phương pháp có thể vẫn thống nhất.
    if forecast.safe_mode:
        sentences.append(text["safe_mode"])
    elif forecast.uncertain:
        sentences.append(text["uncertain"])
    return " ".join(sentences)


def _candidates(
    forecast: Forecast, signals: Sequence[Signal], templates: ExplainTemplates
) -> list[_Candidate]:
    contribution = {
        item.analyzer_id: item.effective_contribution for item in forecast.contributions
    }
    found: list[_Candidate] = []
    for signal in signals:
        if (signal.symbol, signal.as_of_date, signal.horizon) != (
            forecast.symbol,
            forecast.as_of_date,
            forecast.horizon,
        ):
            continue
        for reason in signal.rationale:
            direction = templates.reason_directions.get(reason.code, signal.direction)
            found.append(
                _Candidate(
                    reason=reason,
                    direction=direction,
                    contribution=contribution.get(signal.analyzer_id, 0.0),
                    order=len(found),
                )
            )
    return sorted(found, key=lambda item: (-item.contribution, item.order))


def _split(
    forecast: Forecast, candidates: Sequence[_Candidate]
) -> tuple[list[_Candidate], list[_Candidate]]:
    """Lý do cùng hướng với nhãn và lý do ngược hướng. Nhãn đi ngang: cùng hướng là lý do trung
    tính, ngược hướng là mọi lý do có hướng. Lý do trung tính của nhãn tăng hoặc giảm bị bỏ."""
    wanted = _LABEL_DIRECTION[forecast.label]
    same = [item for item in candidates if item.direction == wanted]
    if wanted == 0:
        return same, [item for item in candidates if item.direction != 0]
    return same, [item for item in candidates if item.direction == -wanted]


def _reason_text(reason: Reason, text: Mapping[str, Any]) -> str:
    """Câu theo mẫu của mã lý do; thiếu mẫu hoặc thiếu số thì dùng `Reason.text` và cảnh báo."""
    template = text["reasons"].get(reason.code)
    if template is None:
        logger.warning(
            "thiếu mẫu câu cho mã lý do %s, dùng văn bản gốc",
            reason.code,
            extra={"event": "explain"},
        )
        return reason.text
    try:
        return str(template.format_map(reason.values))
    except (KeyError, IndexError, ValueError, TypeError):
        logger.warning(
            "mẫu câu của %s không khớp số liệu, dùng văn bản gốc",
            reason.code,
            extra={"event": "explain"},
        )
        return reason.text


def _price_zone(forecast: Forecast, text: Mapping[str, Any]) -> str:
    levels = forecast.key_levels
    parts = []
    for key, values in (
        ("levels_supports", levels.supports),
        ("levels_resistances", levels.resistances),
    ):
        if values:
            parts.append(text[key].format(values=", ".join(f"{value:,.0f}" for value in values)))
    return text["levels"].format(parts="; ".join(parts)) if parts else ""
