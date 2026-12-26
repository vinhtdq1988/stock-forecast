"""Mô hình phân loại đã lưu: xác suất, yếu tố đóng góp và lịch dùng mô hình (spec 003, US2)."""

import math
from datetime import date, timedelta
from typing import Any

import pytest

from stock_analysis.core.learned import Calibration
from stock_analysis.core.linear_model import LinearModel, ModelSchedule, contributions, predict
from stock_analysis.core.ml_features import FEATURES
from tests.helpers.ml_world import model

ROW = (0.05, -0.05, *([0.0] * (len(FEATURES) - 2)))


def test_a_hand_computed_probability() -> None:
    # Đặc trưng đầu chuẩn hóa thành 1: điểm là (1,1; 0; −1,1).
    scores = [math.exp(1.1), 1.0, math.exp(-1.1)]

    found = predict(model(), ROW)

    assert found == pytest.approx([score / sum(scores) for score in scores])
    assert sum(found) == pytest.approx(1.0, abs=1e-12)


def test_the_calibration_is_applied() -> None:
    plain = predict(model(), ROW)
    soft = predict(model(calibration=Calibration(temperature=3.0)), ROW)

    assert soft[0] < plain[0]
    assert sum(soft) == pytest.approx(1.0, abs=1e-12)


def test_a_model_read_back_from_json_gives_the_same_probabilities() -> None:
    original = model()

    loaded = LinearModel.model_validate_json(original.model_dump_json())

    assert loaded == original
    assert predict(loaded, ROW) == predict(original, ROW)


@pytest.mark.parametrize(
    "changes", [{"feature_version": "0"}, {"features": tuple(reversed(FEATURES))}]
)
def test_a_model_of_other_features_is_refused(changes: dict[str, Any]) -> None:
    with pytest.raises(ValueError, match="đặc trưng"):
        predict(model(**changes), ROW)


def test_the_strongest_factors_come_first() -> None:
    # Lớp tăng, trừ trung bình ba lớp: 1·(1 − 0) = 1 và (−1)·(0,6 − 0,1) = −0,5.
    size = len(FEATURES) - 2
    zeros = [0.0] * size
    subject = model(coefficients=((1.0, 0.6, *zeros), (0.0, -0.3, *zeros), (-1.0, 0.0, *zeros)))

    found = contributions(subject, ROW, 0)

    assert [name for name, _ in found[:2]] == [FEATURES[0], FEATURES[1]]
    assert [value for _, value in found[:2]] == pytest.approx([1.0, -0.5])


def test_the_schedule_uses_the_latest_model_not_after_the_day() -> None:
    first, second = date(2020, 1, 1), date(2020, 2, 1)
    both = {"h5": model(first), "h20": model(first)}
    schedule = ModelSchedule(entries=((first, both), (second, {"h5": model(second)})))

    assert schedule.at(first - timedelta(days=1)) == {}
    assert schedule.at(second - timedelta(days=1))["h5"].cutoff == first
    assert schedule.at(second)["h5"].cutoff == second
    # Khung h20 không học được ở mốc sau nên giữ bản cũ.
    assert schedule.at(second)["h20"].cutoff == first
