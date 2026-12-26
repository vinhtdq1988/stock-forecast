"""`sa plugins list`, `sa indicators list` và lỗi cấu hình plugin lúc khởi động (US5-3)."""

import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
import yaml
from typer.testing import CliRunner, Result

from stock_analysis.cli import composition
from stock_analysis.cli.app import app
from stock_analysis.registry import default_registry
from tests.helpers.plugins import copy_plugin, isolated_plugins

ROOT = Path(__file__).resolve().parents[2]
DEFAULT = yaml.safe_load((ROOT / "config" / "default.yaml").read_text(encoding="utf-8"))
TREND = DEFAULT["analyzers"][0]


@pytest.fixture(autouse=True)
def plugins_dir(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Iterator[Path]:
    path = tmp_path / "plugins"
    path.mkdir()
    monkeypatch.chdir(ROOT)
    monkeypatch.setattr(composition, "PLUGINS_DIR", path)
    with isolated_plugins():
        yield path


def override(config: Path, **sections: Any) -> Path:
    data = yaml.safe_load(config.read_text(encoding="utf-8"))
    config.write_text(yaml.safe_dump({**data, **sections}), encoding="utf-8")
    return config


def sa(config: Path, *args: str) -> Result:
    return CliRunner().invoke(app, [*args, "--config", str(config)])


def items(config: Path, *args: str) -> list[dict[str, Any]]:
    result = sa(config, *args, "--json")
    assert result.exit_code == 0, result.output
    found: list[dict[str, Any]] = json.loads(result.stdout)["items"]
    return found


def test_plugins_list_shows_every_plugin_with_its_columns(temp_config: Path) -> None:
    found = items(temp_config, "plugins", "list")

    assert {item["kind"] for item in found} == {
        "datasource",
        "indicator",
        "analyzer",
        "aggregator",
        "exporter",
        "notifier",
    }
    assert {item["id"] for item in found if item["kind"] == "notifier"} == {"telegram", "email"}
    assert {item["id"] for item in found if item["kind"] == "exporter"} == {"markdown", "html"}
    for item in found:
        assert set(item) == {"kind", "id", "version", "source", "enabled"}
        assert item["source"] == "builtin"
    assert {item["id"] for item in found if item["kind"] == "analyzer"} == {
        "trend",
        "momentum",
        "volatility_breakout",
        "volume_wyckoff",
        "patterns",
        "quant",
        "ml_trend",
        "market_context",
        "fundamental",
    }
    off = {item["id"] for item in found if not item["enabled"] and item["kind"] == "analyzer"}
    # Ba phương pháp chờ ablation và ba phương pháp của spec 003 đang tắt.
    assert off == {
        "volume_wyckoff",
        "patterns",
        "quant",
        "ml_trend",
        "market_context",
        "fundamental",
    }


def test_plugins_list_filters_by_kind(temp_config: Path) -> None:
    found = items(temp_config, "plugins", "list", "--kind", "aggregator")

    assert {item["kind"] for item in found} == {"aggregator"}
    assert {item["id"]: item["enabled"] for item in found} == {
        "weighted_vote": True,
        "meta_model": False,
        "regime_weighted": False,
    }


def test_plugins_list_shows_the_exporters(temp_config: Path) -> None:
    found = items(temp_config, "plugins", "list", "--kind", "exporter")

    assert [(item["id"], item["source"], item["enabled"]) for item in found] == [
        ("html", "builtin", True),
        ("markdown", "builtin", True),
    ]


def test_an_unknown_kind_is_a_usage_error(temp_config: Path) -> None:
    result = sa(temp_config, "plugins", "list", "--kind", "khong-co-loai-nay")

    assert result.exit_code == 2
    assert "analyzer" in result.output
    assert "notifier" in result.output


def test_the_notifiers_are_listed_as_off_by_default(temp_config: Path) -> None:
    found = items(temp_config, "plugins", "list", "--kind", "notifier")

    assert {item["id"]: item["enabled"] for item in found} == {"telegram": False, "email": False}


@pytest.mark.parametrize(
    ("enabled", "expected"),
    [
        (True, {"telegram": True, "email": False}),
        # Công tắc chung tắt thì không kênh nào gửi, dù kênh đó bật.
        (False, {"telegram": False, "email": False}),
    ],
)
def test_a_notifier_is_on_only_when_both_switches_are_on(
    temp_config: Path, enabled: bool, expected: dict[str, bool]
) -> None:
    override(temp_config, alerting={"push": {"enabled": enabled, "telegram": {"enabled": True}}})

    found = items(temp_config, "plugins", "list", "--kind", "notifier")

    assert {item["id"]: item["enabled"] for item in found} == expected


def test_plugins_that_are_not_used_are_listed_as_off(temp_config: Path, plugins_dir: Path) -> None:
    module = copy_plugin("dummy_analyzer", plugins_dir)
    override(temp_config, analyzers=[TREND, {"id": "momentum", "enabled": False, "weight": 1.0}])

    found = {i["id"]: i for i in items(temp_config, "plugins", "list", "--kind", "analyzer")}

    assert {name: item["enabled"] for name, item in found.items()} == {
        "dummy": False,
        "momentum": False,
        "trend": True,
        "volatility_breakout": False,
        "volume_wyckoff": False,
        "patterns": False,
        "quant": False,
        "ml_trend": False,
        "market_context": False,
        "fundamental": False,
    }
    assert found["dummy"]["source"] == module.as_posix()


def test_plugins_list_prints_a_line_per_plugin(temp_config: Path) -> None:
    result = sa(temp_config, "plugins", "list", "--kind", "analyzer")

    assert result.exit_code == 0
    [line] = [line for line in result.stdout.splitlines() if " momentum " in line]
    assert all(part in line for part in ("analyzer", "builtin", "bật"))


def test_indicators_list_shows_defaults_and_minimum_sessions(temp_config: Path) -> None:
    found = {item["id"]: item for item in items(temp_config, "indicators", "list")}

    assert sorted(found) == default_registry.ids("indicator")
    assert found["rsi"]["defaults"] == {"n": 14}
    assert found["rsi"]["min_sessions"] == 15
    assert found["rsi"]["version"] == "1"
    assert found["rsi"]["source"] == "builtin"


def test_indicators_list_prints_a_line_per_indicator(temp_config: Path) -> None:
    result = sa(temp_config, "indicators", "list")

    assert result.exit_code == 0
    [line] = [line for line in result.stdout.splitlines() if line.startswith("rsi ")]
    assert "n=14" in line
    assert "15 phiên" in line


@pytest.mark.parametrize(
    ("sections", "path", "reason"),
    [
        (
            {"analyzers": [TREND, {"id": "nope", "enabled": True, "weight": 1.0}]},
            "analyzers.1.id",
            "nope",
        ),
        (
            {"analyzers": [{"id": "nope", "enabled": False, "weight": 1.0}]},
            "analyzers.0.id",
            "nope",
        ),
        (
            {
                "analyzers": [
                    TREND,
                    {"id": "dummy", "enabled": True, "weight": 1.0, "params": {"strength": 5}},
                ]
            },
            "analyzers.1.params",
            "strength",
        ),
        ({"aggregator": {"id": "nope"}}, "aggregator.id", "weighted_vote"),
        ({"aggregator": {"params": {"unknown": 1}}}, "aggregator.params", "unknown"),
        ({"indicators": {"nope": {"n": 1}}}, "indicators.nope", "rsi"),
        ({"indicators": {"rsi": {"window": 9}}}, "indicators.rsi", "window"),
        ({"indicators": {"rsi": {"n": "chín"}}}, "indicators.rsi.n", "số nguyên"),
        ({"data_source": {"primary": "nope"}}, "data_source.primary", "csv_cafef"),
        ({"data_source": {"fallback": ["nope"]}}, "data_source.fallback.0", "nope"),
    ],
)
def test_a_wrong_plugin_setting_stops_at_startup(
    temp_config: Path, plugins_dir: Path, sections: dict[str, Any], path: str, reason: str
) -> None:
    copy_plugin("dummy_analyzer", plugins_dir)
    override(temp_config, **sections)

    # `db status` không dùng plugin nào: lỗi phải lộ ra ngay lúc khởi động.
    result = sa(temp_config, "db", "status")

    assert result.exit_code == 2
    assert path in result.output
    assert reason in result.output


def test_a_disabled_analyzer_is_not_created(temp_config: Path, plugins_dir: Path) -> None:
    copy_plugin("dummy_analyzer", plugins_dir)
    wrong = {"id": "dummy", "enabled": False, "weight": 1.0, "params": {"strength": 5}}
    override(temp_config, analyzers=[TREND, wrong])

    assert sa(temp_config, "config", "validate").exit_code == 0


def test_a_duplicate_id_stops_at_startup(temp_config: Path, plugins_dir: Path) -> None:
    copy_plugin("dummy_analyzer", plugins_dir)
    (plugins_dir / "second.py").write_text(
        (plugins_dir / "dummy_analyzer.py").read_text(encoding="utf-8"), encoding="utf-8"
    )

    result = sa(temp_config, "config", "validate")

    assert result.exit_code == 2
    assert "dummy" in result.output
    assert "second.py" in result.output


def test_a_wrong_parameter_is_reported_without_its_value(temp_config: Path, workdir: Path) -> None:
    override(temp_config, aggregator={"params": {"token": "very-secret-value"}})

    result = sa(temp_config, "config", "validate")
    logs = (workdir / "logs" / "stock_analysis.jsonl").read_text(encoding="utf-8")

    assert result.exit_code == 2
    assert "token" in result.output
    assert "very-secret-value" not in result.output + logs
