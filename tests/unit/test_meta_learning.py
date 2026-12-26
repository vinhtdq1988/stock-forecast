"""Học meta-model từ tín hiệu ngoài mẫu (spec 003, US3)."""

from typing import Any

import pandas as pd
import pytest

from stock_analysis.aggregators.meta_model import MetaModel, MetaModelParams
from stock_analysis.backtest import meta_learning
from stock_analysis.backtest import refit as refit_module
from stock_analysis.backtest.meta_learning import require_out_of_sample
from stock_analysis.backtest.refit import META_GUARD, RefitResult
from stock_analysis.core.regime import RegimeHistory
from tests.helpers.learned import state
from tests.helpers.learning import HORIZONS, SESSIONS, day, learn, learning, tables

PARAMS = MetaModelParams(calibration_sessions=60, min_train_sessions=100)
REGIMES = RegimeHistory(SESSIONS, ["ranging", "trending_up"] * 450)
SETTINGS = learning(min_effective_samples=30, noninferiority_margin=0.02)


def refit(signals: pd.DataFrame, labels: pd.DataFrame, **changes: Any) -> RefitResult:
    values: dict[str, Any] = {
        "aggregator": MetaModel(PARAMS),
        "regimes": REGIMES,
        "learning": SETTINGS,
        "seed": 5,
    }
    return learn(signals, labels, **{**values, **changes})


def guard(result: RefitResult) -> Any:
    [found] = [item for item in result.guards if item.name == META_GUARD]
    return found


def test_the_model_follows_the_better_method_and_is_reproducible() -> None:
    signals, labels = tables()

    result = refit(signals, labels)
    again = refit(signals, labels)

    assert result.outcome == "candidate", result.detail
    assert result.state is not None
    assert again.state is not None
    assert again.state.state_id == result.state.state_id
    params = result.state.params["h5"]
    assert params.meta_model is not None
    # Mô hình đã tự hiệu chỉnh nên không có bộ hiệu chỉnh thứ hai.
    assert params.calibration is None
    up = dict(zip(params.meta_model.features, params.meta_model.coefficients[0], strict=True))
    assert up["good.up"] > abs(up["coin.up"])
    assert guard(result).status == "passed"


def test_the_model_uses_only_labels_known_at_the_cutoff_and_outside_locked_windows() -> None:
    signals, labels = tables()
    locked = [(day(300), day(340))]

    result = refit(signals, labels, locked=locked)

    assert result.state is not None
    model = result.state.params["h5"].meta_model
    assert model is not None
    assert model.cutoff == day(480)
    # Nhãn đáo hạn muộn nhất là phiên 475, nên ngày dự báo muộn nhất là phiên 470.
    assert model.calibrated[1] <= day(470)
    # Mẫu huấn luyện đáo hạn trước ngày đầu của phần hiệu chỉnh.
    assert SESSIONS.index(model.trained[1]) + HORIZONS["h5"] < SESSIONS.index(model.calibrated[0])
    changed = labels.copy()
    hidden = changed["as_of_date"].isin(SESSIONS[295:341]) | (changed["as_of_date"] > SESSIONS[470])
    changed.loc[hidden, "actual"] = "UP"
    other = refit(signals, changed, locked=locked)
    assert other.state is not None
    assert other.state.params["h5"].meta_model == model


def test_in_sample_signals_are_refused() -> None:
    signals, labels = tables()

    with pytest.raises(ValueError, match="trong mẫu"):
        refit(signals, labels, learned_at={day(200): day(201)})
    require_out_of_sample([day(200), day(300)], {day(200): day(200), day(300): day(250)})


def test_a_model_that_cannot_be_learned_keeps_the_old_one(monkeypatch: pytest.MonkeyPatch) -> None:
    signals, labels = tables()
    first = refit(signals, labels)
    assert first.state is not None
    old = first.state.params["h5"]
    monkeypatch.setattr(
        meta_learning, "fit_calibrated", lambda *args, **kwargs: (None, "không hội tụ")
    )
    parent = state("parent", params={"h5": old})

    result = refit(signals, labels, parent=parent)

    assert result.state is not None
    assert result.state.params["h5"].meta_model == old.meta_model
    assert guard(result).status == "insufficient"
    assert "không hội tụ" in guard(result).detail


def test_other_aggregators_never_train_a_meta_model(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*args: Any, **kwargs: Any) -> None:
        raise AssertionError("không được huấn luyện")

    monkeypatch.setattr(refit_module, "train_meta", refuse)

    result = learn(*tables())

    assert result.state is not None
    assert result.state.params["h5"].meta_model is None
    assert META_GUARD not in {item.name for item in result.guards}
