"""Tìm plugin trong `plugins/` và qua entry point `stock_analysis.<loại>`."""

from collections.abc import Iterator
from importlib import metadata
from pathlib import Path

import pytest

from stock_analysis.core.errors import ConfigError
from stock_analysis.plugin_discovery import discover_plugins
from stock_analysis.registry import BUILTIN, default_registry
from tests.helpers.plugins import copy_plugin, isolated_plugins

PLUGIN = """
from stock_analysis.registry import register_analyzer


@register_analyzer("{id}")
class Analyzer:
    version = "1"
"""


@pytest.fixture(autouse=True)
def _isolated() -> Iterator[None]:
    with isolated_plugins():
        yield


@pytest.fixture
def plugins_dir(tmp_path: Path) -> Path:
    path = tmp_path / "plugins"
    path.mkdir()
    return path


def write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def entry_point(
    monkeypatch: pytest.MonkeyPatch, folder: Path, module: str, plugin_id: str
) -> metadata.EntryPoint:
    """Một module cài được, khai báo bằng entry point."""
    write(folder / f"{module}.py", PLUGIN.format(id=plugin_id))
    monkeypatch.syspath_prepend(str(folder))
    return metadata.EntryPoint(plugin_id, module, "stock_analysis.analyzer")


def origin(plugin_id: str) -> str:
    return default_registry.get("analyzer", plugin_id).origin


def test_a_module_in_the_folder_is_registered_with_its_path(plugins_dir: Path) -> None:
    path = copy_plugin("dummy_analyzer", plugins_dir)

    discover_plugins(plugins_dir, entry_points=())

    assert origin("dummy") == path.as_posix()
    assert origin("trend") == BUILTIN


def test_a_package_in_the_folder_can_use_relative_imports(plugins_dir: Path) -> None:
    write(plugins_dir / "bundle" / "names.py", 'NAME = "packaged"\n')
    write(
        plugins_dir / "bundle" / "__init__.py",
        "from stock_analysis.registry import register_analyzer\n"
        "from .names import NAME\n\n\n"
        "@register_analyzer(NAME)\n"
        "class Analyzer:\n"
        '    version = "1"\n',
    )

    discover_plugins(plugins_dir, entry_points=())

    assert origin("packaged") == (plugins_dir / "bundle").as_posix()


def test_private_files_and_plain_folders_are_skipped(plugins_dir: Path) -> None:
    write(plugins_dir / "_draft.py", "raise RuntimeError('không được nạp')\n")
    write(plugins_dir / "data" / "loose.py", "raise RuntimeError('không được nạp')\n")

    discover_plugins(plugins_dir, entry_points=())


def test_a_missing_folder_is_not_an_error(tmp_path: Path) -> None:
    discover_plugins(tmp_path / "không có", entry_points=())


def test_discovering_twice_registers_once(plugins_dir: Path) -> None:
    copy_plugin("dummy_analyzer", plugins_dir)

    discover_plugins(plugins_dir, entry_points=())
    discover_plugins(plugins_dir, entry_points=())

    assert default_registry.ids("analyzer").count("dummy") == 1


def test_an_entry_point_is_loaded_and_named_as_the_source(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, plugins_dir: Path
) -> None:
    found = entry_point(monkeypatch, tmp_path / "installed", "sa_test_plugin_one", "installed")

    discover_plugins(plugins_dir, entry_points=[found])

    assert origin("installed") == "entry point stock_analysis.analyzer:installed"


def test_installed_entry_points_are_read_by_default(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, plugins_dir: Path
) -> None:
    found = entry_point(monkeypatch, tmp_path / "installed", "sa_test_plugin_two", "installed")
    monkeypatch.setattr(
        metadata, "entry_points", lambda *, group: [found] if group == found.group else []
    )

    discover_plugins(plugins_dir)

    assert origin("installed").startswith("entry point ")


def test_an_id_of_a_builtin_plugin_cannot_be_taken(plugins_dir: Path) -> None:
    path = write(plugins_dir / "copy_of_trend.py", PLUGIN.format(id="trend"))

    with pytest.raises(ConfigError) as error:
        discover_plugins(plugins_dir, entry_points=())

    message = str(error.value)
    assert "trend" in message
    assert BUILTIN in message
    assert path.as_posix() in message


def test_two_files_cannot_share_an_id(plugins_dir: Path) -> None:
    first = write(plugins_dir / "a.py", PLUGIN.format(id="twin"))
    second = write(plugins_dir / "b.py", PLUGIN.format(id="twin"))

    with pytest.raises(ConfigError) as error:
        discover_plugins(plugins_dir, entry_points=())

    assert first.as_posix() in str(error.value)
    assert second.as_posix() in str(error.value)


def test_a_folder_plugin_and_an_entry_point_cannot_share_an_id(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, plugins_dir: Path
) -> None:
    path = write(plugins_dir / "a.py", PLUGIN.format(id="twin"))
    found = entry_point(monkeypatch, tmp_path / "installed", "sa_test_plugin_three", "twin")

    with pytest.raises(ConfigError) as error:
        discover_plugins(plugins_dir, entry_points=[found])

    assert path.as_posix() in str(error.value)
    assert "entry point stock_analysis.analyzer:twin" in str(error.value)


def test_a_broken_plugin_names_its_file_and_leaves_nothing_behind(plugins_dir: Path) -> None:
    path = write(plugins_dir / "half.py", PLUGIN.format(id="half") + "\nimport không_tồn_tại\n")

    for _ in range(2):  # lần sau vẫn báo đúng lỗi, không báo trùng id
        with pytest.raises(ConfigError) as error:
            discover_plugins(plugins_dir, entry_points=())

        assert path.as_posix() in str(error.value)
        assert "không_tồn_tại" in str(error.value)
        assert "half" not in default_registry.ids("analyzer")
