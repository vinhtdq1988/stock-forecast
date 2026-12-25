"""Lưới độ nhạy tham số (FR-029, FR-030): kiểm lưới, đếm điểm, độ ổn định và cảnh báo."""

from typing import Any

import pandas as pd
import pytest

from stock_analysis.backtest.sensitivity import (
    evaluate_grid,
    grid_points,
    grid_specs,
    parse_grid,
    score,
    split_windows,
)
from stock_analysis.config.schema import SensitivityConfig, TrendParams
from stock_analysis.core.errors import ConfigError

MODELS = {"trend": (TrendParams, TrendParams().model_dump())}


def grid(params: dict[str, Any], **extra: Any) -> dict[str, Any]:
    return {"analyzer": "trend", "params": params} | extra


@pytest.mark.parametrize(
    "data",
    [
        grid({"k": [0.5, 1.0]}),
        grid({"labels.k": [0.5]}),
        grid({"fast": [10]}, k=[1.0]),
        grid({"fast": [10]}, labels={"k": 1.0}),
    ],
)
def test_changing_k_or_the_labels_is_refused_with_the_reason(data: dict[str, Any]) -> None:
    with pytest.raises(ConfigError, match="định nghĩa nhãn"):
        parse_grid(data, analyzers=MODELS)


@pytest.mark.parametrize(
    "data",
    [
        grid({"unknown": [1]}),
        grid({"fast": [10, 10]}),
        grid({"fast": []}),
        grid({}),
        grid({"fast": [-1]}),
        {"analyzer": "nope", "params": {"fast": [1]}},
        {"params": {"fast": [1]}},
        grid({"fast": [10]}, extra=1),
    ],
)
def test_an_invalid_grid_is_refused(data: dict[str, Any]) -> None:
    with pytest.raises(ConfigError):
        parse_grid(data, analyzers=MODELS)


def test_a_three_by_two_grid_has_six_points_and_six_variants() -> None:
    found = parse_grid(grid({"fast": [10, 15, 30], "slow": [60, 100]}), analyzers=MODELS)

    points = grid_points(found)
    assert len(points) == 6
    specs = grid_specs("current", found, lambda point: f"{point['fast']}-{point['slow']}")
    assert specs[0] == "current"
    assert len(specs) == 7


def test_a_point_equal_to_the_current_structure_is_not_counted_twice() -> None:
    found = parse_grid(grid({"fast": [20, 30]}), analyzers=MODELS)

    specs = grid_specs("current", found, lambda p: "current" if p["fast"] == 20 else "other")

    assert specs == ["current", "other"]


def frame(labels: list[str], actual: list[str], window: str = "w1") -> pd.DataFrame:
    return pd.DataFrame(
        {
            "horizon": "h5",
            "window_id": window,
            "p_up": [1.0 if label == "UP" else 0.0 for label in labels],
            "p_side": [1.0 if label == "SIDEWAYS" else 0.0 for label in labels],
            "p_down": [1.0 if label == "DOWN" else 0.0 for label in labels],
            "label": labels,
            "actual": actual,
        }
    )


def test_score_matches_a_hand_computation() -> None:
    found = score(frame(["UP", "UP", "DOWN", "SIDEWAYS"], ["UP", "DOWN", "DOWN", "UP"]))

    assert found["balanced_accuracy"] == pytest.approx(0.5)  # recall UP 1/2, DOWN 1/2
    assert found["hit_rate"] == pytest.approx(2 / 3)
    assert found["brier"] == pytest.approx(1.0)  # hai dòng sai, mỗi dòng Brier 2


def test_the_last_windows_are_out_of_sample() -> None:
    assert split_windows(["a", "b", "c"], 2) == (["a"], ["b", "c"])
    with pytest.raises(ConfigError, match="cửa sổ"):
        split_windows(["a", "b"], 2)


def points(in_sample: list[int], out_sample: list[int]) -> list[tuple[dict[str, Any], Any]]:
    """Mỗi điểm đúng `n` trên 10 dòng trong mẫu (`w1`) và ngoài mẫu (`w2`)."""

    def rows(correct: int, window: str) -> pd.DataFrame:
        return frame(["UP"] * correct + ["DOWN"] * (10 - correct), ["UP"] * 10, window)

    return [
        ({"fast": 10 + i}, pd.concat([rows(a, "w1"), rows(b, "w2")], ignore_index=True))
        for i, (a, b) in enumerate(zip(in_sample, out_sample, strict=True))
    ]


def run(in_sample: list[int], out_sample: list[int], **changes: Any) -> dict[str, Any]:
    config = SensitivityConfig(max_param_ratio=1.0).model_copy(update=changes)
    found = evaluate_grid(
        points(in_sample, out_sample),
        in_sample=["w1"],
        out_of_sample=["w2"],
        metric="balanced_accuracy",
        config=config,
    )
    return dict(found["h5"])


def test_a_lone_peak_is_warned_and_a_flat_grid_is_not() -> None:
    peak = run([9, 5, 5, 5, 5], [9, 5, 5, 5, 5])
    flat = run([6, 6, 6, 6, 6], [6, 6, 6, 6, 6])

    assert peak["stable_share"] == pytest.approx(0.2)
    assert peak["best"] == {"fast": 10}
    assert any("đỉnh nhọn" in line for line in peak["warnings"])
    assert flat["stable_share"] == 1.0
    assert flat["warnings"] == []


def test_a_best_point_that_fails_out_of_sample_is_warned() -> None:
    found = run([9, 9], [4, 4])

    assert any("trong mẫu hơn hẳn ngoài mẫu" in line for line in found["warnings"])
    assert found["points"][0]["in_sample"]["balanced_accuracy"] == pytest.approx(0.9)
    assert found["points"][0]["out_of_sample"]["balanced_accuracy"] == pytest.approx(0.4)


def test_too_many_parameters_for_the_sample_is_warned() -> None:
    found = run([6, 6], [6, 6], max_param_ratio=0.05)  # 1 tham số trên 10 mẫu = 0,1

    assert any("số tham số" in line for line in found["warnings"])
