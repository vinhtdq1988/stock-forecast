"""Thứ tự ưu tiên khi nạp cấu hình, và `config/default.yaml` khớp hợp đồng."""

import re
from pathlib import Path
from typing import Any

import pytest
import yaml

from stock_analysis.config.loader import load_config
from stock_analysis.core.errors import ConfigError

ROOT = Path(__file__).resolve().parents[2]
CONTRACT = ROOT / "specs" / "001-trend-forecast-poc" / "contracts" / "config.md"


def contract_block() -> str:
    match = re.search(r"```yaml\n(.*?)```", CONTRACT.read_text(encoding="utf-8"), re.DOTALL)
    assert match is not None
    return match.group(1)


@pytest.fixture
def project(tmp_path: Path) -> Path:
    """Thư mục dự án giả chỉ có `config/default.yaml`."""
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "default.yaml").write_text(contract_block(), encoding="utf-8")
    return tmp_path


def write(path: Path, data: Any) -> Path:
    path.write_text(yaml.safe_dump(data), encoding="utf-8")
    return path


def test_default_yaml_is_valid_and_matches_the_contract() -> None:
    default = yaml.safe_load((ROOT / "config" / "default.yaml").read_text(encoding="utf-8"))

    assert default == yaml.safe_load(contract_block())
    assert load_config(base_dir=ROOT, env={}).labels.k == 0.5
    assert set(default["significance"]) == {
        "alpha",
        "correction",
        "min_occurrences",
        "permutations",
    }
    assert default["significance"] == {
        "alpha": 0.05,
        "correction": "holm",
        "min_occurrences": 30,
        "permutations": 2000,
    }
    assert default["learning"]["enabled"] is False
    assert len(default["learning"]) == 12
    assert set(default["monitoring"]["drift"]) == {
        "window",
        "quantile",
        "consecutive_sessions",
        "revision_lookback",
    }
    assert default["monitoring"]["safe_mode"] == {"enabled": True, "fallback": "previous_state"}


def test_default_only(project: Path) -> None:
    assert load_config(base_dir=project, env={}).logging.level == "INFO"


def test_local_file_overrides_default(project: Path) -> None:
    write(project / "config" / "local.yaml", {"logging": {"level": "DEBUG"}})

    config = load_config(base_dir=project, env={})

    assert config.logging.level == "DEBUG"
    assert config.logging.backup_count == 10, "khóa không ghi đè phải giữ nguyên"


def test_explicit_file_replaces_local_file(project: Path) -> None:
    write(project / "config" / "local.yaml", {"logging": {"level": "DEBUG", "backup_count": 1}})
    other = write(project / "other.yaml", {"logging": {"level": "ERROR"}})

    config = load_config(other, base_dir=project, env={})

    assert (config.logging.level, config.logging.backup_count) == ("ERROR", 10)


def test_environment_overrides_file_and_arguments_override_environment(project: Path) -> None:
    write(project / "config" / "local.yaml", {"logging": {"level": "DEBUG", "backup_count": 1}})
    env = {"SA_LOGGING__LEVEL": "WARNING", "SA_LOGGING__BACKUP_COUNT": "3", "PATH": "x"}

    from_env = load_config(base_dir=project, env=env)
    from_args = load_config(base_dir=project, env=env, overrides={"logging": {"level": "ERROR"}})

    assert (from_env.logging.level, from_env.logging.backup_count) == ("WARNING", 3)
    assert (from_args.logging.level, from_args.logging.backup_count) == ("ERROR", 3)


def test_environment_matches_existing_keys_ignoring_case(project: Path) -> None:
    env = {"SA_MARKET_RULES__EXCHANGES__HOSE__LOT_SIZE": "10"}

    config = load_config(base_dir=project, env=env)

    assert list(config.market_rules.exchanges) == ["HOSE"]
    assert config.market_rules.exchanges["HOSE"].lot_size == 10


def test_a_list_is_replaced_not_merged(project: Path) -> None:
    write(project / "config" / "local.yaml", {"universe": {"indices": ["VN30"]}})

    assert load_config(base_dir=project, env={}).universe.indices == ("VN30",)


def test_unknown_environment_key_is_reported(project: Path) -> None:
    with pytest.raises(ConfigError, match=r"logging_level"):
        load_config(base_dir=project, env={"SA_LOGGING_LEVEL": "DEBUG"})


def test_bad_value_names_the_key(project: Path) -> None:
    write(project / "config" / "local.yaml", {"labels": {"k": -1}})

    with pytest.raises(ConfigError, match=r"labels\.k"):
        load_config(base_dir=project, env={})


@pytest.mark.parametrize("content", ["labels: [", "- just\n- a list\n"])
def test_unreadable_file_is_a_config_error(project: Path, content: str) -> None:
    (project / "config" / "local.yaml").write_text(content, encoding="utf-8")

    with pytest.raises(ConfigError, match=r"local\.yaml"):
        load_config(base_dir=project, env={})


def test_empty_local_file_changes_nothing(project: Path) -> None:
    (project / "config" / "local.yaml").write_text("# trống\n", encoding="utf-8")

    assert load_config(base_dir=project, env={}).logging.level == "INFO"


def test_missing_files_are_reported(project: Path, tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match=r"nope\.yaml"):
        load_config(tmp_path / "nope.yaml", base_dir=project, env={})
    with pytest.raises(ConfigError, match=r"default\.yaml"):
        load_config(base_dir=tmp_path / "empty", env={})


def test_temp_config_fixture_keeps_writes_inside_workdir(temp_config: Path, workdir: Path) -> None:
    config = load_config(temp_config, base_dir=ROOT, env={})

    assert workdir in config.storage.db_path.parents
    assert workdir in config.logging.dir.parents
