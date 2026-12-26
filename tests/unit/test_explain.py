"""Giải thích bằng câu văn: nhất quán với nhãn, chọn lý do, xác định, từ ngữ theo hiệu chỉnh."""

import logging
import re
from datetime import date
from typing import Any

import pytest

from stock_analysis.analyzers.momentum import MomentumAnalyzer
from stock_analysis.analyzers.trend import TrendAnalyzer
from stock_analysis.analyzers.volatility_breakout import VolatilityBreakoutAnalyzer
from stock_analysis.config.schema import ExplanationConfig
from stock_analysis.core.explain import ExplainTemplates, explain, score_term
from stock_analysis.core.models import (
    Contribution,
    Direction,
    Forecast,
    ForecastLabel,
    KeyLevels,
    LabelRule,
    Language,
    Reason,
    Signal,
)
from stock_analysis.reporting.locales import explain_templates, load_locales, reason_codes_of
from tests.helpers.indicators import load_builtin_plugins

load_builtin_plugins()

AS_OF = date(2024, 6, 28)
SETTINGS = ExplanationConfig(max_same_direction=3, max_opposing=2)
PROBS: dict[str, tuple[float, float, float]] = {
    "UP": (0.6, 0.25, 0.15),
    "SIDEWAYS": (0.2, 0.6, 0.2),
    "DOWN": (0.15, 0.25, 0.6),
}


def templates() -> ExplainTemplates:
    directions: dict[str, Direction] = {}
    for analyzer in (TrendAnalyzer, MomentumAnalyzer, VolatilityBreakoutAnalyzer):
        directions |= reason_codes_of(analyzer)
    return explain_templates(load_locales(), directions)


TEMPLATES = templates()


def forecast(
    label: ForecastLabel = "UP",
    *,
    uncertain: bool = False,
    contributions: dict[str, float] | None = None,
    levels: KeyLevels | None = None,
) -> Forecast:
    p_up, p_side, p_down = PROBS[label]
    return Forecast(
        symbol="MBB",
        as_of_date=AS_OF,
        horizon="h5",
        p_up=p_up,
        p_side=p_side,
        p_down=p_down,
        label=label,
        uncertain=uncertain,
        confidence=0.5,
        agreement=0.8,
        key_levels=levels if levels is not None else KeyLevels(),
        contributions=tuple(
            Contribution(analyzer_id=name, weight=1.0, direction=1, effective_contribution=value)
            for name, value in (contributions or {}).items()
        ),
        aggregator_id="weighted_vote",
        label_rule=LabelRule(method="atr", horizon_sessions=5, thr=0.02),
        ref_close=20_000.0,
        data_cutoff=AS_OF,
    )


def signal(analyzer: str, direction: Direction, *reasons: tuple[str, dict[str, Any]]) -> Signal:
    return Signal(
        symbol="MBB",
        as_of_date=AS_OF,
        analyzer_id=analyzer,
        analyzer_version="1",
        horizon="h5",
        direction=direction,
        strength=0.5,
        confidence=0.5,
        rationale=tuple(Reason(code=code, text=f"gốc {code}", values=v) for code, v in reasons),
    )


def sentences(text: str) -> list[str]:
    return re.split(r"(?<=\.)\s+", text.strip())


# --- câu mở đầu không mâu thuẫn với nhãn -------------------------------------------------------

WORDS = {
    "vi": {"UP": "tăng", "DOWN": "giảm", "SIDEWAYS": "đi ngang"},
    "en": {"UP": "uptrend", "DOWN": "downtrend", "SIDEWAYS": "sideways"},
}


@pytest.mark.parametrize("lang", ["vi", "en"])
@pytest.mark.parametrize("label", ["UP", "DOWN", "SIDEWAYS"])
def test_the_opening_sentence_has_only_the_word_of_its_own_label(
    lang: Language, label: Any
) -> None:
    trend = signal("trend", 1, ("TREND_MA_UP", {"score": 0.5}))
    flat = signal("trend", 0, ("TREND_FLAT", {"adx": 12.0}))
    text = explain(forecast(label), [trend, flat], TEMPLATES, SETTINGS, lang)

    opening = sentences(text)[0]

    assert WORDS[lang][label] in opening
    for other, word in WORDS[lang].items():
        if other != label:
            assert word not in opening
    assert "MBB" in opening
    assert "5" in opening


@pytest.mark.parametrize("lang", ["vi", "en"])
def test_the_opening_names_the_chosen_class_score_and_the_agreement(lang: Language) -> None:
    text = explain(forecast("DOWN"), [], TEMPLATES, SETTINGS, lang)

    opening = sentences(text)[0]

    assert "60%" in opening
    assert "80%" in opening


# --- chế độ thị trường -------------------------------------------------------------------------

REGIME_SENTENCES = {
    "vi": {
        "trending_up": "Chế độ thị trường: xu hướng tăng.",
        "trending_down": "Chế độ thị trường: xu hướng giảm.",
        "ranging": "Chế độ thị trường: đi ngang.",
        "high_vol": "Chế độ thị trường: biến động mạnh.",
    },
    "en": {
        "trending_up": "Market regime: trending up.",
        "trending_down": "Market regime: trending down.",
        "ranging": "Market regime: ranging.",
        "high_vol": "Market regime: high volatility.",
    },
}


@pytest.mark.parametrize("lang", ["vi", "en"])
def test_the_regime_is_named_only_when_the_forecast_has_one(lang: Language) -> None:
    plain = explain(forecast(), [], TEMPLATES, SETTINGS, lang)

    for name, sentence in REGIME_SENTENCES[lang].items():
        given = forecast().model_copy(update={"regime": name})
        text = explain(given, [], TEMPLATES, SETTINGS, lang)
        assert sentence in text
        # Bỏ câu này đi thì còn đúng nguyên văn cũ.
        assert text.replace(f" {sentence}", "") == plain
    assert "Chế độ thị trường" not in plain
    assert "Market regime" not in plain


# --- chọn lý do --------------------------------------------------------------------------------


def busy_signals() -> list[Signal]:
    return [
        signal(
            "trend",
            1,
            ("TREND_MA_UP", {"score": 0.5}),
            ("TREND_MACD_UP", {"score": 1.0}),
            ("TREND_DMI_UP", {"score": 0.8}),
            ("TREND_DOW_DOWN", {"score": -1.0}),
        ),
        signal("momentum", 1, ("MOMENTUM_CONTINUE_UP", {"rsi": 65.0, "adx": 30.0})),
        signal("volatility_breakout", -1, ("BREAKOUT_DOWN", {"level": 19500.0, "squeezed": False})),
        signal("other", -1, ("DIVERGENCE_DOWN", {"rsi": 70.0})),
    ]


def test_at_most_k_reasons_in_the_same_direction_ordered_by_contribution() -> None:
    contributions = {"trend": 0.05, "momentum": 0.3, "volatility_breakout": 0.0}

    text = explain(forecast(contributions=contributions), busy_signals(), TEMPLATES, SETTINGS, "en")

    reasons_sentence = next(s for s in sentences(text) if s.startswith("Reasons:"))
    assert reasons_sentence.count(";") == 2  # đúng ba lý do
    assert reasons_sentence.index("RSI=65") < reasons_sentence.index("moving averages")
    assert "MACD" in reasons_sentence
    assert "ADX/DMI" not in reasons_sentence  # lý do thứ tư của phương pháp xu thế bị cắt


def test_the_limits_come_from_the_settings() -> None:
    settings = ExplanationConfig(max_same_direction=1, max_opposing=1)

    text = explain(forecast(), busy_signals(), TEMPLATES, settings, "en")

    reasons_sentence = next(s for s in sentences(text) if s.startswith("Reasons:"))
    opposing = next(s for s in sentences(text) if s.startswith("However:"))
    assert ";" not in reasons_sentence
    assert ";" not in opposing


def test_opposing_reasons_open_with_however_and_never_exceed_m() -> None:
    contributions = {"trend": 0.5, "volatility_breakout": 0.2, "other": 0.1}

    text = explain(forecast(contributions=contributions), busy_signals(), TEMPLATES, SETTINGS, "en")

    opposing = next(s for s in sentences(text) if s.startswith("However:"))
    assert opposing.count(";") == 1  # M = 2
    assert "swing highs and lows are falling" in opposing
    assert "broke below" in opposing
    assert "divergence" not in opposing  # lý do thứ ba bị cắt


def test_vietnamese_opposing_reasons_open_with_tuy_nhien() -> None:
    text = explain(forecast(), busy_signals(), TEMPLATES, SETTINGS, "vi")

    assert any(s.startswith("Tuy nhiên:") for s in sentences(text))


def test_without_opposing_reasons_there_is_no_however_sentence() -> None:
    only_same = [signal("trend", 1, ("TREND_MA_UP", {"score": 0.5}))]

    text = explain(forecast(), only_same, TEMPLATES, SETTINGS, "en")

    assert "However" not in text


def test_a_zero_limit_leaves_that_part_out() -> None:
    settings = ExplanationConfig(max_same_direction=0, max_opposing=0)

    text = explain(forecast(), busy_signals(), TEMPLATES, settings, "en")

    assert "Reasons:" not in text
    assert "However" not in text


def test_a_sideways_forecast_lists_neutral_reasons_first_and_directional_ones_as_opposing() -> None:
    signals = [
        signal("trend", 0, ("TREND_FLAT", {"adx": 12.0})),
        signal("momentum", 1, ("MOMENTUM_CONTINUE_UP", {"rsi": 65.0, "adx": 30.0})),
    ]

    text = explain(forecast("SIDEWAYS"), signals, TEMPLATES, SETTINGS, "en")

    assert "no clear trend" in next(s for s in sentences(text) if s.startswith("Reasons:"))
    assert "RSI=65" in next(s for s in sentences(text) if s.startswith("However:"))


def test_only_signals_of_the_forecast_horizon_are_used() -> None:
    other_horizon = signal("trend", 1, ("TREND_MA_UP", {"score": 0.5})).model_copy(
        update={"horizon": "h20"}
    )

    text = explain(forecast(), [other_horizon], TEMPLATES, SETTINGS, "en")

    assert "Reasons:" not in text


# --- xác định, vùng giá, ghi chú, mẫu thiếu -----------------------------------------------------


def test_the_same_input_gives_the_same_text() -> None:
    first = explain(forecast(), busy_signals(), TEMPLATES, SETTINGS, "vi")
    second = explain(forecast(), busy_signals(), TEMPLATES, SETTINGS, "vi")

    assert first == second


def test_the_price_zone_lists_supports_and_resistances() -> None:
    levels = KeyLevels(supports=(19_500.0, 19_000.0), resistances=(21_000.0,))

    text = explain(forecast(levels=levels), [], TEMPLATES, SETTINGS, "en")

    zone = next(s for s in sentences(text) if s.startswith("Price zone:"))
    assert "19,500" in zone
    assert "21,000" in zone


def test_no_levels_means_no_price_zone_sentence() -> None:
    assert "Price zone" not in explain(forecast(), [], TEMPLATES, SETTINGS, "en")


def test_an_uncertain_forecast_carries_the_note_and_a_certain_one_does_not() -> None:
    assert "uncertain" in explain(forecast(uncertain=True), [], TEMPLATES, SETTINGS, "en")
    assert "uncertain" not in explain(forecast(), [], TEMPLATES, SETTINGS, "en")
    assert "bất định" in explain(forecast(uncertain=True), [], TEMPLATES, SETTINGS, "vi")


@pytest.mark.parametrize(("lang", "word"), [("vi", "chế độ an toàn"), ("en", "safe mode")])
def test_a_safe_mode_forecast_says_so_and_a_normal_one_does_not(lang: Language, word: str) -> None:
    safe = forecast(uncertain=True).model_copy(update={"safe_mode": True})

    text = explain(safe, [], TEMPLATES, SETTINGS, lang)

    assert word in text
    assert word not in explain(forecast(uncertain=True), [], TEMPLATES, SETTINGS, lang)
    # Dự báo bất định vì safe mode, không phải vì các phương pháp trái nhau.
    assert str(TEMPLATES.texts[lang]["uncertain"]) not in text


def test_a_reason_without_a_template_falls_back_to_its_text_and_logs_a_warning(
    caplog: pytest.LogCaptureFixture,
) -> None:
    custom = [signal("plugin_x", 1, ("PLUGIN_X_STRONG", {"v": 1}))]

    with caplog.at_level(logging.WARNING):
        text = explain(forecast(), custom, TEMPLATES, SETTINGS, "en")

    assert "gốc PLUGIN_X_STRONG" in text
    assert any("PLUGIN_X_STRONG" in record.getMessage() for record in caplog.records)


def test_a_template_that_needs_a_missing_value_falls_back_too(
    caplog: pytest.LogCaptureFixture,
) -> None:
    broken = [signal("trend", 1, ("TREND_MA_UP", {}))]

    with caplog.at_level(logging.WARNING):
        text = explain(forecast(), broken, TEMPLATES, SETTINGS, "en")

    assert "gốc TREND_MA_UP" in text
    assert caplog.records


def test_an_unknown_language_is_an_error() -> None:
    unknown: Any = "fr"

    with pytest.raises(KeyError):
        explain(forecast(), [], TEMPLATES, SETTINGS, unknown)


# --- từ gọi con số theo hiệu chỉnh --------------------------------------------------------------


@pytest.mark.parametrize(
    ("lang", "word", "forbidden"),
    [("vi", "điểm tin cậy", "xác suất"), ("en", "confidence score", "probability")],
)
def test_an_uncalibrated_forecast_never_says_probability(
    lang: Language, word: str, forbidden: str
) -> None:
    text = explain(
        forecast(uncertain=True, levels=KeyLevels(supports=(19_000.0,))),
        busy_signals(),
        TEMPLATES,
        SETTINGS,
        lang,
    )

    assert word in text
    assert forbidden not in text.lower()
    assert score_term(TEMPLATES, lang, calibrated=False) == word


@pytest.mark.parametrize(("lang", "word"), [("vi", "xác suất"), ("en", "probability")])
def test_a_calibrated_forecast_may_say_probability(lang: Language, word: str) -> None:
    # `Forecast` hiện chỉ cho `calibrated = False`, nên kiểm trực tiếp hàm chọn từ.
    assert score_term(TEMPLATES, lang, calibrated=True) == word
