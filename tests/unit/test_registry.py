"""Sổ đăng ký plugin: tạo theo `id`, kiểm tham số lúc khởi tạo, bỏ qua plugin tắt."""

from typing import Any

import pandas as pd
import pytest
from pydantic import BaseModel, ConfigDict

from stock_analysis import registry as registry_module
from stock_analysis.core.errors import ConfigError
from stock_analysis.registry import (
    Registry,
    register_aggregator,
    register_analyzer,
    register_datasource,
    register_exporter,
    register_indicator,
    register_notifier,
)


class PluginParams(BaseModel):
    model_config = ConfigDict(extra="forbid")

    n: int = 3


class Plugin:
    version = "1"
    Params = PluginParams
    created = 0

    def __init__(self, params: PluginParams, store: Any = None) -> None:
        type(self).created += 1
        self.params = params
        self.store = store


class Plain:
    version = "2"

    def __init__(self, size: int = 1) -> None:
        self.size = size


@pytest.fixture
def registry() -> Registry:
    result = Registry()
    register_analyzer("demo", registry=result)(Plugin)
    register_datasource("plain", registry=result)(Plain)
    return result


def test_create_by_id_validates_params_and_passes_dependencies(registry: Registry) -> None:
    plugin = registry.create("analyzer", "demo", {"n": 5}, store="kho")

    assert isinstance(plugin, Plugin)
    assert (plugin.params.n, plugin.store) == (5, "kho")


def test_plugin_without_params_model_gets_keyword_arguments(registry: Registry) -> None:
    assert registry.create("datasource", "plain", {"size": 7}).size == 7


def test_entries_report_id_version_and_origin(registry: Registry) -> None:
    listed = [(e.kind, e.id, e.version, e.origin) for e in registry.entries()]

    assert listed == [("analyzer", "demo", "1", "builtin"), ("datasource", "plain", "2", "builtin")]
    assert [e.id for e in registry.entries("analyzer")] == ["demo"]
    assert registry.ids("aggregator") == []


def test_duplicate_id_is_an_error(registry: Registry) -> None:
    with pytest.raises(ConfigError, match="demo"):
        register_analyzer("demo", registry=registry)(Plain)


def test_same_id_in_another_kind_is_allowed(registry: Registry) -> None:
    register_aggregator("demo", registry=registry)(Plain)

    assert registry.ids("aggregator") == ["demo"]


def test_an_exporter_is_registered_and_created_like_any_other_plugin(registry: Registry) -> None:
    register_exporter("demo", registry=registry)(Plain)

    assert registry.ids("exporter") == ["demo"]
    assert [(e.kind, e.id) for e in registry.entries("exporter")] == [("exporter", "demo")]
    assert registry.create("exporter", "demo", {"size": 4}).size == 4
    # Cùng `id` ở loại khác vẫn là hai plugin khác nhau.
    assert registry.ids("analyzer") == ["demo"]


def test_an_exporter_id_can_only_be_registered_once(registry: Registry) -> None:
    register_exporter("demo", registry=registry)(Plain)

    with pytest.raises(ConfigError, match="exporter"):
        register_exporter("demo", registry=registry)(Plain)


def test_a_notifier_is_a_plugin_kind_of_its_own(registry: Registry) -> None:
    register_notifier("demo", registry=registry)(Plain)

    assert registry.ids("notifier") == ["demo"]
    assert registry.create("notifier", "demo", {"size": 4}).size == 4
    with pytest.raises(ConfigError, match="notifier"):
        register_notifier("demo", registry=registry)(Plain)


def test_unknown_id_lists_the_valid_ones(registry: Registry) -> None:
    with pytest.raises(ConfigError, match=r"nope.*demo"):
        registry.create("analyzer", "nope")


@pytest.mark.parametrize(
    ("kind", "plugin_id", "params"),
    [
        ("analyzer", "demo", {"n": "nhiều"}),
        ("analyzer", "demo", {"surprise": 1}),
        ("datasource", "plain", {"surprise": 1}),
    ],
)
def test_bad_params_fail_at_creation(
    registry: Registry, kind: registry_module.Kind, plugin_id: str, params: dict[str, Any]
) -> None:
    with pytest.raises(ConfigError, match=plugin_id):
        registry.create(kind, plugin_id, params)


def test_disabled_plugins_are_not_created(registry: Registry) -> None:
    Plugin.created = 0

    assert registry.create("analyzer", "demo", enabled=False) is None
    assert Plugin.created == 0


def test_indicator_declaration_and_binding() -> None:
    registry = Registry()

    @register_indicator(
        id="double",
        version="1",
        inputs=("close",),
        outputs=("double",),
        defaults={"n": 2},
        min_lookback=lambda p: int(p["n"]) + 1,
        registry=registry,
    )
    def double(bars: pd.DataFrame, n: int) -> pd.DataFrame:
        return (bars["close"] * n).to_frame("double")

    bound = registry.create("indicator", "double", {"n": 10})

    assert (bound.params, bound.min_lookback) == ({"n": 10}, 11)
    assert bound.compute(pd.DataFrame({"close": [1.0]}))["double"].tolist() == [10.0]
    assert registry.create("indicator", "double").params == {"n": 2}
    with pytest.raises(ConfigError, match="double"):
        registry.create("indicator", "double", {"m": 1})


def test_decorators_use_the_shared_registry_by_default() -> None:
    register_datasource("only-for-this-test")(Plain)
    try:
        assert registry_module.create("datasource", "only-for-this-test").size == 1
    finally:
        registry_module.default_registry.unregister("datasource", "only-for-this-test")
