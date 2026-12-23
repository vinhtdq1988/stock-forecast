"""Mẫu câu hai ngôn ngữ: hai file cùng bộ khóa, mọi mã lý do có mẫu (FR-012, tiêu chí 8)."""

from pathlib import Path
from typing import Any

import pytest
import yaml

from stock_analysis.analyzers.momentum import MomentumAnalyzer
from stock_analysis.analyzers.trend import TrendAnalyzer
from stock_analysis.analyzers.volatility_breakout import VolatilityBreakoutAnalyzer
from stock_analysis.config.schema import MomentumParams, TrendParams, VolatilityBreakoutParams
from stock_analysis.core.errors import ConfigError
from stock_analysis.core.models import LANGUAGES
from stock_analysis.reporting.locales import (
    explain_templates,
    flat_keys,
    load_locales,
    reason_codes_of,
)
from tests.helpers.analysis import context_at
from tests.helpers.bars import constant_price, falling, rising, sideways, squeeze_breakout
from tests.helpers.indicators import load_builtin_plugins

load_builtin_plugins()


def write_locale(directory: Path, lang: str, data: dict[str, Any]) -> None:
    (directory / f"{lang}.yaml").write_text(
        yaml.safe_dump(data, allow_unicode=True), encoding="utf-8"
    )


def test_both_shipped_files_are_loaded_with_the_same_keys() -> None:
    locales = load_locales()

    assert set(locales.texts) == set(LANGUAGES)
    assert flat_keys(locales.texts["vi"]) == flat_keys(locales.texts["en"])
    assert flat_keys(locales.texts["vi"])


def test_a_template_is_looked_up_by_language() -> None:
    locales = load_locales()

    assert locales.lookup("vi", "explain.score_term.confidence") == "điểm tin cậy"
    assert locales.lookup("en", "explain.score_term.confidence") == "confidence score"


def test_an_unknown_language_is_an_error_that_lists_the_valid_ones() -> None:
    locales = load_locales()

    with pytest.raises(ConfigError, match=r"fr.*vi.*en|fr.*en.*vi"):
        locales.lookup("fr", "explain.score_term.confidence")


def test_an_unknown_key_is_an_error_not_an_empty_string() -> None:
    locales = load_locales()

    with pytest.raises(ConfigError, match="explain.no_such_key"):
        locales.lookup("vi", "explain.no_such_key")


def test_files_with_different_keys_are_rejected_and_the_missing_key_is_named(
    tmp_path: Path,
) -> None:
    write_locale(tmp_path, "vi", {"explain": {"a": "một", "b": "hai"}})
    write_locale(tmp_path, "en", {"explain": {"a": "one"}})

    with pytest.raises(ConfigError, match=r"explain\.b"):
        load_locales(tmp_path)


def test_a_missing_language_file_is_rejected(tmp_path: Path) -> None:
    write_locale(tmp_path, "vi", {"explain": {"a": "một"}})

    with pytest.raises(ConfigError, match="en"):
        load_locales(tmp_path)


def test_the_template_version_changes_when_a_template_changes(tmp_path: Path) -> None:
    write_locale(tmp_path, "vi", {"explain": {"a": "một"}})
    write_locale(tmp_path, "en", {"explain": {"a": "one"}})
    first = explain_templates(load_locales(tmp_path), {}).version
    write_locale(tmp_path, "en", {"explain": {"a": "uno"}})

    second = explain_templates(load_locales(tmp_path), {}).version

    assert first != second
    assert len(first) == len(second) == 12


# --- mọi mã lý do có mẫu ở cả hai file ----------------------------------------------------------

ANALYZERS = (TrendAnalyzer, MomentumAnalyzer, VolatilityBreakoutAnalyzer)


@pytest.mark.parametrize("analyzer", ANALYZERS, ids=lambda cls: cls.id)
@pytest.mark.parametrize("lang", LANGUAGES)
def test_every_declared_reason_code_has_a_template_in_both_languages(
    analyzer: Any, lang: str
) -> None:
    locales = load_locales()
    codes = reason_codes_of(analyzer)

    assert codes, f"{analyzer.id} chưa khai báo REASON_CODES"
    for code in codes:
        assert locales.lookup(lang, f"explain.reasons.{code}")


def emitted_codes() -> dict[str, set[str]]:
    """Mã `Reason.code` do từng phương pháp thật phát ra trên dữ liệu mẫu."""
    found: dict[str, set[str]] = {"trend": set(), "momentum": set(), "volatility_breakout": set()}
    trend = TrendAnalyzer(TrendParams())
    momentum = MomentumAnalyzer(MomentumParams())
    breakout = VolatilityBreakoutAnalyzer(VolatilityBreakoutParams())
    for bars in (rising(300), falling(300), sideways(300), constant_price(200)):
        for position in range(100, len(bars), 7):
            context = context_at(bars, position)
            for analyzer in (trend, momentum):
                for signal in analyzer.analyze(context):
                    found[analyzer.id] |= {reason.code for reason in signal.rationale}
    for direction in (1, -1):
        bars = squeeze_breakout(300, squeeze=40, after=5, direction=direction)
        for signal in breakout.analyze(context_at(bars, len(bars) - 5)):
            found["volatility_breakout"] |= {reason.code for reason in signal.rationale}
    return found


def test_every_code_a_real_analyzer_emits_is_declared_and_has_a_direction_that_matches() -> None:
    emitted = emitted_codes()

    for analyzer in ANALYZERS:
        declared = reason_codes_of(analyzer)
        assert emitted[analyzer.id] <= set(declared), (
            f"{analyzer.id} phát mã chưa khai báo: {sorted(emitted[analyzer.id] - set(declared))}"
        )
    assert emitted["trend"], "dữ liệu mẫu phải làm phương pháp xu thế phát ít nhất một lý do"
    assert emitted["volatility_breakout"] == {"BREAKOUT_UP", "BREAKOUT_DOWN"}


def test_declared_directions_follow_the_meaning_of_the_code() -> None:
    codes = {code: d for analyzer in ANALYZERS for code, d in reason_codes_of(analyzer).items()}

    assert codes["TREND_MA_UP"] == 1
    assert codes["TREND_DOW_DOWN"] == -1
    assert codes["TREND_FLAT"] == 0
    assert codes["MOMENTUM_OVERSOLD"] == 1
    assert codes["MOMENTUM_OVERBOUGHT"] == -1
    assert codes["BREAKOUT_UP"] == 1
    assert codes["BREAKOUT_DOWN"] == -1


def test_adding_reason_codes_does_not_change_the_analyzer_versions() -> None:
    assert (TrendAnalyzer.version, VolatilityBreakoutAnalyzer.version) == ("1", "1")
    assert MomentumAnalyzer.version == "2"
