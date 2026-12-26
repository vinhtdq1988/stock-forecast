"""`ml_trend`: chỉ dùng mô hình đã duyệt, cho xác suất ba lớp và yếu tố đóng góp (tiêu chí 3)."""

from datetime import date
from typing import Any

import pandas as pd
import pytest

from stock_analysis.analyzers.ml_trend import MlTrendAnalyzer
from stock_analysis.config.schema import MlTrendParams
from stock_analysis.core.analyzer import run_analyzers
from stock_analysis.core.context import AnalysisContext
from stock_analysis.core.linear_model import LinearModel, contributions, predict
from stock_analysis.core.ml_features import latest_features
from stock_analysis.indicators.engine import IndicatorEngine
from stock_analysis.reporting.locales import load_locales
from tests.helpers.analysis import HORIZONS, price_table
from tests.helpers.bars import falling, rising
from tests.helpers.ml_world import model

LEARNED_AT = date(2000, 1, 3)


def context(bars: pd.DataFrame, models: dict[str, LinearModel] | None) -> AnalysisContext:
    return AnalysisContext(
        symbol="MBB",
        as_of=bars["date"].iloc[-1].date(),
        horizons=HORIZONS,
        bars=bars,
        index_bars=bars,
        indicators=IndicatorEngine(),
        models=models,
    )


def analyzer(**params: float) -> Any:
    return MlTrendAnalyzer(MlTrendParams.model_validate(params))


@pytest.fixture
def bars() -> pd.DataFrame:
    return price_table(rising(200))


@pytest.mark.parametrize("models", [None, {}])
def test_without_an_approved_model_there_is_no_signal(
    bars: pd.DataFrame, models: dict[str, LinearModel] | None
) -> None:
    outcome = run_analyzers((analyzer(),), context(bars, models))

    assert outcome.signals == ()
    assert outcome.errors == {}


def test_only_the_horizon_with_a_model_gets_a_signal(bars: pd.DataFrame) -> None:
    found = analyzer().analyze(context(bars, {"h5": model(LEARNED_AT)}))

    assert [item.horizon for item in found] == ["h5"]


def test_the_signal_carries_the_probabilities_of_the_model(bars: pd.DataFrame) -> None:
    learned = model(LEARNED_AT)
    features = latest_features(bars, bars)
    assert features is not None

    [found] = analyzer().analyze(context(bars, {"h5": learned}))

    assert found.probs is not None
    points = (found.probs.up, found.probs.side, found.probs.down)
    assert points == pytest.approx(predict(learned, features))
    assert sum(points) == pytest.approx(1.0)
    assert found.metadata["model_cutoff"] == "2000-01-03"


def test_the_strongest_factors_come_first(bars: pd.DataFrame) -> None:
    learned = model(LEARNED_AT)
    features = latest_features(bars, bars)
    assert features is not None

    [found] = analyzer(min_edge=0.0, top_features=1).analyze(context(bars, {"h5": learned}))

    name, value = contributions(learned, features, 0)[0]
    assert name == "return_5"
    assert found.metadata["top_features"] == [[name, pytest.approx(value, abs=1e-6)]]
    assert [reason.code for reason in found.rationale] == [
        "ML_TREND_UP",
        "ML_FACTOR_RETURN_5_UP",
    ]


@pytest.mark.parametrize(
    ("series", "direction", "code"),
    [(rising(200), 1, "ML_TREND_UP"), (falling(200), -1, "ML_TREND_DOWN")],
)
def test_the_direction_follows_the_larger_probability(
    series: pd.DataFrame, direction: int, code: str
) -> None:
    learned = model(LEARNED_AT, intercepts=(0.0, -5.0, 0.0), scales=(0.001,) * 10)

    [found] = analyzer().analyze(context(price_table(series), {"h5": learned}))

    assert found.direction == direction
    assert found.rationale[0].code == code


@pytest.mark.parametrize("intercepts", [(0.0, 5.0, 0.0), (0.0, -5.0, 0.0)])
def test_sideways_or_a_small_edge_gives_no_direction(
    bars: pd.DataFrame, intercepts: tuple[float, float, float]
) -> None:
    flat = model(LEARNED_AT, intercepts=intercepts, coefficients=((0.0,) * 10,) * 3)

    [found] = analyzer().analyze(context(bars, {"h5": flat}))

    assert found.direction == 0
    assert found.rationale == ()
    assert found.probs is not None


def test_a_model_of_another_feature_version_is_an_isolated_error(bars: pd.DataFrame) -> None:
    old = model(LEARNED_AT, feature_version="0")

    outcome = run_analyzers((analyzer(),), context(bars, {"h5": old}))

    assert "học lại" in outcome.errors["ml_trend"]


def test_missing_index_history_gives_no_signal(bars: pd.DataFrame) -> None:
    found = AnalysisContext(
        symbol="MBB",
        as_of=bars["date"].iloc[-1].date(),
        horizons=HORIZONS,
        bars=bars,
        index_bars=bars.iloc[:0],
        indicators=IndicatorEngine(),
        models={"h5": model(LEARNED_AT)},
    )

    assert analyzer().analyze(found) == []


@pytest.mark.parametrize("language", ["vi", "en"])
def test_every_reason_has_a_sentence_in_both_languages(language: str) -> None:
    locales = load_locales()

    for code in MlTrendAnalyzer.REASON_CODES:
        assert locales.lookup(language, f"explain.reasons.{code}").format(chance=0.6)


def test_a_factor_that_disagrees_is_reported_for_the_other_direction(bars: pd.DataFrame) -> None:
    """Đặc trưng đầu (lợi suất 5 phiên, đang dương) kéo xuống, nhưng hệ số tự do thắng."""
    zeros = (0.0,) * 9
    against = model(
        LEARNED_AT,
        intercepts=(4.0, 0.0, 0.0),
        coefficients=((-1.0, *zeros), (0.0, *zeros), (1.0, *zeros)),
    )

    [found] = analyzer(top_features=1).analyze(context(bars, {"h5": against}))

    assert found.direction == 1
    assert [reason.code for reason in found.rationale] == [
        "ML_TREND_UP",
        "ML_FACTOR_RETURN_5_DOWN",
    ]
