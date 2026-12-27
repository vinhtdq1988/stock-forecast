"""`config_version` và `model_spec_version` theo `contracts/config.md`."""

import json
import re
from pathlib import Path
from typing import Any

import pytest
import yaml

from stock_analysis.aggregators.frame import FRAME_VERSION
from stock_analysis.cli.composition import load_builtin_plugins
from stock_analysis.config.schema import AppConfig, parse_config
from stock_analysis.config.version import (
    config_version,
    model_spec_version,
    read_versioned_files,
    snapshot,
)
from stock_analysis.core.adjustment.factors import ADJUSTMENT_VERSION
from stock_analysis.core.labels import LABELS_VERSION
from stock_analysis.registry import default_registry

CONTRACT = (
    Path(__file__).resolve().parents[2]
    / "specs"
    / "001-trend-forecast-poc"
    / "contracts"
    / "config.md"
)
COMPONENTS = ("trend@1", "momentum@1", "rsi@1", "adjustment@1", "forecast_frame@1")
FILES = {"calendar": "holidays: []\n", "corporate_actions": ""}

Data = dict[str, Any]


def defaults() -> Data:
    match = re.search(r"```yaml\n(.*?)```", CONTRACT.read_text(encoding="utf-8"), re.DOTALL)
    assert match is not None
    data: Data = yaml.safe_load(match.group(1))
    return data


def config(data: Data | None = None) -> AppConfig:
    return parse_config(data if data is not None else defaults())


def reversed_keys(value: Any) -> Any:
    if isinstance(value, dict):
        return {key: reversed_keys(value[key]) for key in reversed(list(value))}
    if isinstance(value, list):
        return [reversed_keys(item) for item in value]
    return value


def test_versions_are_twelve_hex_characters() -> None:
    for version in (config_version(config(), FILES), model_spec_version(config(), COMPONENTS)):
        assert re.fullmatch(r"[0-9a-f]{12}", version)


def test_key_order_does_not_matter() -> None:
    other = config(reversed_keys(defaults()))

    assert config_version(other, FILES) == config_version(config(), FILES)
    assert model_spec_version(other, COMPONENTS) == model_spec_version(config(), COMPONENTS)


def test_component_order_does_not_matter() -> None:
    assert model_spec_version(config(), COMPONENTS[::-1]) == model_spec_version(
        config(), COMPONENTS
    )


@pytest.mark.parametrize(
    ("group", "key", "value"),
    [
        ("logging", "level", "DEBUG"),
        ("schedule", "retry_minutes", 10),
        ("storage", "raw_dir", "elsewhere"),
        ("universe", "indices", []),
        ("backtest", "seed", 1),
    ],
)
def test_changes_that_keep_the_model(group: str, key: str, value: Any) -> None:
    data = defaults()
    data[group][key] = value

    assert model_spec_version(config(data), COMPONENTS) == model_spec_version(config(), COMPONENTS)
    assert config_version(config(data), FILES) != config_version(config(), FILES)


def test_symbol_list_does_not_change_the_model() -> None:
    data = defaults()
    data["universe"]["symbols"] = data["universe"]["symbols"][:2]

    assert model_spec_version(config(data), COMPONENTS) == model_spec_version(config(), COMPONENTS)


def _set(data: Data, path: str, value: Any) -> None:
    target: Any = data
    *parents, last = path.split(".")
    for part in parents:
        target = target[int(part)] if isinstance(target, list) else target[part]
    target[last] = value


@pytest.mark.parametrize(
    ("path", "value"),
    [
        ("labels.k", 0.6),
        ("analyzers.0.params.dead_zone", 0.25),
        ("analyzers.1.weight", 2.0),
        ("analyzers.2.enabled", False),
        ("aggregator.p_min", 0.5),
        ("quality.min_history_sessions", 300),
        ("corporate_actions.inferred_min_change", 0.004),
        ("indicators.rsi", {"n": 10}),
    ],
)
def test_changes_that_make_a_new_model(path: str, value: Any) -> None:
    data = defaults()
    _set(data, path, value)

    assert model_spec_version(config(data), COMPONENTS) != model_spec_version(config(), COMPONENTS)


@pytest.mark.parametrize("changed", ["trend@2", "adjustment@2", "forecast_frame@2"])
def test_new_component_version_makes_a_new_model(changed: str) -> None:
    components = [changed if c.split("@")[0] == changed.split("@")[0] else c for c in COMPONENTS]

    assert model_spec_version(config(), components) != model_spec_version(config(), COMPONENTS)


def test_disabled_analyzer_is_not_part_of_the_model() -> None:
    data = defaults()
    data["analyzers"][2]["enabled"] = False
    removed = defaults()
    del removed["analyzers"][2]

    assert model_spec_version(config(data), COMPONENTS) == model_spec_version(
        config(removed), COMPONENTS
    )


def learning(**changes: Any) -> AppConfig:
    data = defaults()
    data["learning"] = {**data.get("learning", {}), **changes}
    return config(data)


def test_learning_is_not_part_of_the_model_while_it_is_off() -> None:
    without = defaults()
    without.pop("learning", None)
    expected = model_spec_version(config(without), COMPONENTS)

    assert model_spec_version(learning(enabled=False), COMPONENTS) == expected
    assert model_spec_version(learning(enabled=False, shrinkage=0.9), COMPONENTS) == expected


def test_turning_learning_on_makes_a_new_model() -> None:
    on = model_spec_version(learning(enabled=True), COMPONENTS)

    assert on != model_spec_version(config(), COMPONENTS)
    assert on != model_spec_version(learning(enabled=True, shrinkage=0.9), COMPONENTS)


def test_reminders_and_monitoring_never_change_the_learning_model() -> None:
    on = model_spec_version(learning(enabled=True), COMPONENTS)
    data = defaults()
    data["learning"] = {"enabled": True}
    data["monitoring"] = {"drift": {"window": 90}, "safe_mode": {"enabled": False}}

    assert (
        model_spec_version(learning(enabled=True, approval_reminder_sessions=9), COMPONENTS) == on
    )
    assert model_spec_version(config(data), COMPONENTS) == on


def registered_components(found: AppConfig) -> list[str]:
    """`id@version` như `AppContext.component_versions`, chỉ tính plugin có sẵn của dự án.

    Test khác có thể đăng ký plugin giả trong cùng tiến trình, nên lọc theo module.
    """
    load_builtin_plugins()
    used = {("aggregator", found.aggregator.id)}
    used |= {("analyzer", item.id) for item in found.analyzers if item.enabled}
    plugins = [
        f"{entry.id}@{entry.version}"
        for entry in default_registry.entries()
        if (entry.kind == "indicator" or (entry.kind, entry.id) in used)
        # Chỉ báo được bọc trong `IndicatorDefinition`, nên phải xem module của hàm bên trong.
        and getattr(entry.factory, "function", entry.factory).__module__.startswith(
            "stock_analysis."
        )
    ]
    return [*plugins, LABELS_VERSION, ADJUSTMENT_VERSION, FRAME_VERSION]


# Mã của champion đang tích lũy dự báo thật. Test này đỏ nghĩa là chuỗi dự báo đó sẽ bị cắt: hãy
# bỏ thay đổi đã gây ra, đừng sửa mã ở đây.
CHAMPION_SPECS = {False: "f8afede867e2", True: "fafcae0b9e44"}


@pytest.mark.parametrize("enabled", [False, True])
def test_the_default_champion_keeps_its_model_spec(enabled: bool) -> None:
    found = learning(enabled=enabled)

    assert model_spec_version(found, registered_components(found)) == CHAMPION_SPECS[enabled]


def test_champion_challenger_does_not_change_the_model() -> None:
    data = defaults()
    data["champion_challenger"] = {"max_challengers": 1, "non_inferiority_margin": 0.01}

    assert model_spec_version(config(data), COMPONENTS) == model_spec_version(config(), COMPONENTS)
    assert config_version(config(data), FILES) != config_version(config(), FILES)


@pytest.mark.parametrize("changes", [None, {"capital": 5_000_000}, {"signal_fields": ["p_up"]}])
def test_simulation_does_not_change_the_champion(changes: Data | None) -> None:
    data = defaults()
    data.pop("simulation", None)
    if changes is not None:
        data["simulation"] = changes
    found = config(data)

    assert model_spec_version(found, registered_components(found)) == CHAMPION_SPECS[False]


@pytest.mark.parametrize("name", ["calendar", "corporate_actions"])
def test_file_content_is_part_of_config_version_only(name: str) -> None:
    changed = {**FILES, name: "changed: true\n"}

    assert config_version(config(), changed) != config_version(config(), FILES)


def test_secrets_are_not_stored_in_the_snapshot() -> None:
    fake = "abc123secret"  # pragma: allowlist secret
    data = defaults()
    data["indicators"] = {"external": {"api_key": f"key-{fake}", "n": 3}}
    data["aggregator"]["params"] = {"token": fake, "password": fake}

    text = json.dumps(snapshot(config(data), FILES), ensure_ascii=False)

    assert fake not in text
    assert '"n": 3' in text
    other = defaults()
    other["indicators"] = {"external": {"api_key": f"new-{fake}", "n": 3}}
    assert config_version(config(other), FILES) == config_version(config(data), FILES)


def test_snapshot_paths_do_not_depend_on_the_operating_system() -> None:
    assert snapshot(config(), FILES)["storage"]["db_path"] == "data/db/stock_analysis.sqlite"


def test_read_versioned_files(tmp_path: Path) -> None:
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "holidays_vn.yaml").write_text("a: 1\n", encoding="utf-8")

    files = read_versioned_files(config(), base_dir=tmp_path)

    assert files == {"calendar": "a: 1\n", "corporate_actions": None}
