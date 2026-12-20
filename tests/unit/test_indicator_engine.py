"""Engine chỉ báo: gọi theo `id`, lưu đệm, tham số ghi đè từ cấu hình."""

from collections.abc import Mapping
from typing import Any

import pandas as pd
import pytest

from stock_analysis.core.errors import ConfigError
from stock_analysis.indicators.engine import IndicatorEngine
from stock_analysis.registry import Registry, register_indicator
from tests.helpers.bars import rising, sideways


@pytest.fixture
def calls() -> list[dict[str, Any]]:
    return []


@pytest.fixture
def registry(calls: list[dict[str, Any]]) -> Registry:
    built = Registry()

    @register_indicator(
        id="scaled",
        version="1",
        inputs=("close",),
        outputs=("value",),
        min_lookback=lambda p: 1,
        defaults={"factor": 2.0},
        registry=built,
    )
    def scaled(bars: pd.DataFrame, factor: float) -> pd.DataFrame:
        calls.append({"factor": factor})
        return pd.DataFrame({"value": bars["close"] * factor})

    return built


def engine(registry: Registry, overrides: Mapping[str, Mapping[str, Any]] | None = None) -> Any:
    return IndicatorEngine(overrides or {}, registry=registry)


def test_a_repeated_call_comes_from_the_cache(
    registry: Registry, calls: list[dict[str, Any]]
) -> None:
    subject = engine(registry)

    first = subject.compute("MBB", "scaled", rising(20))
    second = subject.compute("MBB", "scaled", rising(20))

    assert len(calls) == 1
    pd.testing.assert_frame_equal(first, second)


def test_the_cache_is_keyed_by_symbol_params_and_data(
    registry: Registry, calls: list[dict[str, Any]]
) -> None:
    subject = engine(registry)

    subject.compute("MBB", "scaled", rising(20))
    subject.compute("SSI", "scaled", rising(20))
    subject.compute("MBB", "scaled", rising(20), factor=3.0)
    subject.compute("MBB", "scaled", sideways(20))

    assert len(calls) == 4


def test_changing_the_returned_frame_does_not_change_the_cache(registry: Registry) -> None:
    subject = engine(registry)

    first = subject.compute("MBB", "scaled", rising(20))
    first.iloc[0, 0] = -1.0

    assert subject.compute("MBB", "scaled", rising(20)).iloc[0, 0] > 0


def test_params_from_config_replace_the_defaults(
    registry: Registry, calls: list[dict[str, Any]]
) -> None:
    subject = engine(registry, {"scaled": {"factor": 5.0}})

    subject.compute("MBB", "scaled", rising(5))
    subject.compute("MBB", "scaled", rising(5), factor=7.0)

    assert [call["factor"] for call in calls] == [5.0, 7.0]


def test_an_unknown_indicator_is_an_error(registry: Registry) -> None:
    with pytest.raises(ConfigError, match="scaled"):
        engine(registry).compute("MBB", "nothing", rising(5))


@pytest.mark.parametrize("overrides", [{"nothing": {}}, {"scaled": {"length": 3}}])
def test_wrong_overrides_stop_at_start(
    registry: Registry, overrides: dict[str, dict[str, Any]]
) -> None:
    with pytest.raises(ConfigError):
        engine(registry, overrides)
