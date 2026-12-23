"""`ForecastExplanation`: giải thích lưu bất biến cùng dự báo (FR-012)."""

import pytest
from pydantic import ValidationError

from stock_analysis.core.models import ForecastExplanation


def make(**changes: object) -> ForecastExplanation:
    values: dict[str, object] = {
        "forecast_id": "forecast-1",
        "lang": "vi",
        "text": "Xu thế tăng.",
        "template_version": "abc123def456",
        "backfilled": False,
    }
    return ForecastExplanation.model_validate({**values, **changes})


def test_a_valid_explanation_keeps_every_field() -> None:
    explanation = make()

    assert explanation.forecast_id == "forecast-1"
    assert explanation.lang == "vi"
    assert explanation.text == "Xu thế tăng."
    assert explanation.template_version == "abc123def456"
    assert explanation.backfilled is False


def test_backfilled_defaults_to_false() -> None:
    explanation = ForecastExplanation(
        forecast_id="f", lang="en", text="Uptrend.", template_version="v1"
    )

    assert explanation.backfilled is False


def test_an_explanation_is_immutable() -> None:
    explanation = make()

    with pytest.raises(ValidationError):
        explanation.text = "đổi"


def test_an_unknown_field_is_rejected() -> None:
    with pytest.raises(ValidationError):
        make(surprise=1)


@pytest.mark.parametrize("lang", ["fr", "VI", ""])
def test_only_vi_and_en_are_accepted(lang: str) -> None:
    with pytest.raises(ValidationError):
        make(lang=lang)


@pytest.mark.parametrize("field", ["forecast_id", "text", "template_version"])
def test_empty_text_fields_are_rejected(field: str) -> None:
    with pytest.raises(ValidationError):
        make(**{field: ""})
