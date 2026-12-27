"""Cấu hình mặc định: phương pháp mới đang tắt và không làm đổi `model_spec_version`."""

from pathlib import Path
from typing import Any

import pytest
import yaml

from stock_analysis.cli.composition import AppContext, load_builtin_plugins
from stock_analysis.config.loader import load_config
from stock_analysis.config.schema import AppConfig, SimulationConfig, parse_config
from stock_analysis.config.version import model_spec_version
from stock_analysis.registry import default_registry
from tests.helpers.plugins import isolated_plugins

ROOT = Path(__file__).resolve().parents[2]
DEFAULT: dict[str, Any] = yaml.safe_load(
    (ROOT / "config" / "default.yaml").read_text(encoding="utf-8")
)
NEW = ("volume_wyckoff", "patterns", "quant")
NEW_INDICATORS = ("log_return", "moments", "acf", "hurst", "zscore", "linreg", "ewma_vol")

load_builtin_plugins()


def config_with(*, keep: tuple[str, ...] = NEW, enabled: str | None = None) -> AppConfig:
    """Cấu hình mặc định, chỉ giữ các mục mới trong `keep`, bật mục `enabled`."""
    analyzers = [
        {**item, "enabled": True} if item["id"] == enabled else item
        for item in DEFAULT["analyzers"]
        if item["id"] not in NEW or item["id"] in keep
    ]
    return parse_config({**DEFAULT, "analyzers": analyzers})


def components(config: AppConfig) -> list[str]:
    context = AppContext.__new__(AppContext)
    return context.component_versions(config)


def spec(config: AppConfig) -> str:
    return model_spec_version(config, components(config))


def test_the_new_analyzers_are_off_by_default() -> None:
    states = {item["id"]: item["enabled"] for item in DEFAULT["analyzers"]}

    assert {name: states[name] for name in NEW} == dict.fromkeys(NEW, False)


def test_the_simulation_section_is_written_out_with_the_values_of_the_schema() -> None:
    config = parse_config(DEFAULT)

    assert config.simulation == SimulationConfig()
    assert set(DEFAULT["simulation"]) == set(SimulationConfig.model_fields)


def test_the_simulation_config_never_points_at_the_real_database() -> None:
    real = parse_config(DEFAULT).storage
    found = load_config(ROOT / "config" / "simulation.yaml", base_dir=ROOT, env={})

    assert found.storage.db_path != real.db_path
    assert found.storage.artifacts_dir != real.artifacts_dir
    assert found.simulation == SimulationConfig()
    assert spec(found) == spec(parse_config(DEFAULT))


@pytest.mark.parametrize("name", NEW)
def test_a_disabled_entry_does_not_change_the_model_spec(name: str) -> None:
    without = config_with(keep=tuple(other for other in NEW if other != name))

    assert components(without) == components(config_with())
    assert spec(without) == spec(config_with())
    assert spec(config_with(enabled=name)) != spec(config_with())


def test_only_the_seven_new_indicators_change_the_versions() -> None:
    config = config_with()
    after, after_spec = components(config), spec(config)

    with isolated_plugins():
        removed = {
            entry.id: entry
            for entry in default_registry.entries("indicator")
            if entry.id in NEW_INDICATORS
        }
        for name in removed:
            default_registry.unregister("indicator", name)
        try:
            before, before_spec = components(config), spec(config)
        finally:
            for name, entry in removed.items():
                default_registry.register("indicator", name, entry.factory, origin=entry.origin)

    assert len(removed) == len(NEW_INDICATORS)
    assert set(after) - set(before) == {f"{n}@{e.version}" for n, e in removed.items()}
    assert set(before) <= set(after)
    assert before_spec != after_spec
