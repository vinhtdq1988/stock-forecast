"""Thêm một phương pháp bằng một module và một đoạn cấu hình (US5-1, SC-010)."""

import hashlib
import json
from collections.abc import Callable, Iterator
from datetime import date, datetime
from pathlib import Path
from typing import Any

import pytest
import yaml
from typer.testing import CliRunner

from stock_analysis.cli import composition
from stock_analysis.cli.app import app
from stock_analysis.config.loader import load_config
from tests.helpers.cafef_zip import build_zip
from tests.helpers.plugins import copy_plugin, isolated_plugins

ROOT = Path(__file__).resolve().parents[2]
CORE = ROOT / "src" / "stock_analysis" / "core"


@pytest.fixture(autouse=True)
def _isolated() -> Iterator[None]:
    with isolated_plugins():
        yield


@pytest.fixture
def plugins_dir(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    path = tmp_path / "plugins"
    path.mkdir()
    monkeypatch.setattr(composition, "PLUGINS_DIR", path)
    return path


def add_analyzer(config: Path, plugin_id: str) -> None:
    """Đoạn cấu hình của người dùng: danh sách phương pháp cũ cộng một dòng mới."""
    default = yaml.safe_load((ROOT / "config" / "default.yaml").read_text(encoding="utf-8"))
    data = yaml.safe_load(config.read_text(encoding="utf-8"))
    data["analyzers"] = [*default["analyzers"], {"id": plugin_id, "enabled": True, "weight": 1.0}]
    config.write_text(yaml.safe_dump(data), encoding="utf-8")


def sa_json(config: Path, *args: str) -> dict[str, Any]:
    result = CliRunner().invoke(app, [*args, "--config", str(config), "--json"])
    assert result.exit_code == 0, result.output
    payload: dict[str, Any] = json.loads(result.stdout)
    return payload


def core_files() -> dict[str, str]:
    return {
        path.relative_to(CORE).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in CORE.rglob("*.py")
    }


def test_a_new_analyzer_takes_part_in_the_forecasts_without_touching_core(
    temp_config: Path,
    tmp_path: Path,
    plugins_dir: Path,
    fixed_clock: Callable[[datetime], None],
) -> None:
    fixed_clock(datetime(2026, 12, 18, 22))  # noqa: DTZ001 - giờ Việt Nam
    before = core_files()
    module = copy_plugin("dummy_analyzer", plugins_dir)
    add_analyzer(temp_config, "dummy")

    listed = sa_json(temp_config, "plugins", "list", "--kind", "analyzer")
    files = []
    for dataset in ("raw", "adjusted", "index"):
        files += ["--file", str(build_zip(dataset, date(2026, 12, 18), tmp_path / "in"))]
    for command in (["ingest", *files], ["quality"], ["adjust"]):
        sa_json(temp_config, *command)
    analyzed = sa_json(temp_config, "analyze", "--date", "2024-06-28", "--symbols", "MBB")

    [dummy] = [item for item in listed["items"] if item["id"] == "dummy"]
    assert (dummy["source"], dummy["enabled"]) == (module.as_posix(), True)
    assert len(analyzed["items"]) == 2
    for item in analyzed["items"]:
        [contribution] = [c for c in item["contributions"] if c["analyzer_id"] == "dummy"]
        assert (contribution["direction"], contribution["weight"]) == (1, 1.0)
        assert any(reason["analyzer_id"] == "dummy" for reason in item["reasons"])
    assert core_files() == before


def test_the_backtest_worker_processes_find_the_plugin_too(
    temp_config: Path, plugins_dir: Path
) -> None:
    """Tiến trình con nhận một hàm dựng mô hình và một sổ đăng ký chưa có plugin ngoài."""
    copy_plugin("dummy_analyzer", plugins_dir)
    add_analyzer(temp_config, "dummy")
    config = load_config(temp_config, base_dir=ROOT)

    factory = composition.forecast_model_factory(config, plugins_dir)
    model = factory()

    assert [analyzer.id for analyzer in model.analyzers][-1] == "dummy"
    assert model.weights["dummy"] == 1.0
