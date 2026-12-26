"""`sa config validate|show` và `sa db migrate|status` với cơ sở dữ liệu tạm."""

import json
import uuid
from pathlib import Path
from typing import Any

import pytest
import yaml
from typer.testing import CliRunner, Result

from stock_analysis.aggregators.weighted_vote import WeightedVote, WeightedVoteParams
from stock_analysis.cli.app import app
from stock_analysis.registry import register_aggregator
from tests.helpers.plugins import isolated_plugins

ROOT = Path(__file__).resolve().parents[2]
runner = CliRunner()


@pytest.fixture(autouse=True)
def project_directory(monkeypatch: pytest.MonkeyPatch) -> None:
    """Lệnh đọc `config/default.yaml` theo thư mục làm việc."""
    monkeypatch.chdir(ROOT)


def sa(*args: str) -> Result:
    return runner.invoke(app, list(args))


def sa_json(*args: str) -> tuple[int, dict[str, Any]]:
    result = sa(*args, "--json")
    payload = json.loads(result.stdout)
    assert set(payload) == {"run_id", "status", "items", "errors"}
    assert uuid.UUID(payload["run_id"])
    return result.exit_code, payload


def override(config: Path, extra: dict[str, Any]) -> Path:
    data = yaml.safe_load(config.read_text(encoding="utf-8"))
    for key, value in extra.items():
        data[key] = {**data.get(key, {}), **value}
    config.write_text(yaml.safe_dump(data), encoding="utf-8")
    return config


@pytest.mark.parametrize(
    "command", [("config", "validate"), ("config", "show"), ("db", "migrate"), ("db", "status")]
)
def test_every_command_prints_its_run_id(temp_config: Path, command: tuple[str, str]) -> None:
    result = sa(*command, "--config", str(temp_config))

    assert result.exit_code == 0, result.output
    run_id = result.stdout.split("run_id: ")[1].split()[0]
    assert uuid.UUID(run_id)


def test_validate_reports_the_version(temp_config: Path, workdir: Path) -> None:
    code, payload = sa_json("config", "validate", "--config", str(temp_config))

    assert (code, payload["status"], payload["errors"]) == (0, "ok", [])
    assert len(payload["items"][0]["config_version"]) == 12
    assert not (workdir / "db").exists(), "kiểm tra cấu hình không được tạo cơ sở dữ liệu"


def test_commands_write_logs_with_the_run_id(temp_config: Path, workdir: Path) -> None:
    _, payload = sa_json("config", "validate", "--config", str(temp_config))

    lines = (workdir / "logs" / "stock_analysis.jsonl").read_text(encoding="utf-8").splitlines()

    assert {json.loads(line)["run_id"] for line in lines} == {payload["run_id"]}


class TokenParams(WeightedVoteParams):
    token: str = ""


class TokenAggregator(WeightedVote):
    """Cách tổng hợp mẫu có tham số bí mật, vì plugin có sẵn không có tham số nào."""

    id = "needs_token"
    Params = TokenParams


def test_show_prints_both_versions_and_hides_secrets(temp_config: Path) -> None:
    aggregator = {"id": "needs_token", "params": {"token": "very-secret-value"}}
    override(temp_config, {"aggregator": aggregator})

    with isolated_plugins():
        register_aggregator("needs_token")(TokenAggregator)
        result = sa("config", "show", "--config", str(temp_config))
        code, payload = sa_json("config", "show", "--config", str(temp_config))

    assert code == 0
    assert "very-secret-value" not in result.output + json.dumps(payload)
    item = payload["items"][0]
    assert len(item["config_version"]) == len(item["model_spec_version"]) == 12
    assert item["config"]["labels"]["k"] == 0.5
    assert item["config"]["evaluation"] == {"revision_tolerance": 0.005}
    assert item["config"]["monitoring"] == {
        "disk_percent_max": 80,
        "data_stale_sessions": 1,
        "scorecard_windows": [60, 120, 250],
        "scorecard_band": [0.05, 0.95],
        "min_effective_samples": 30,
        "drift": {
            "window": 60,
            "quantile": 0.99,
            "consecutive_sessions": 5,
            "revision_lookback": 5,
        },
        "safe_mode": {"enabled": True, "fallback": "previous_state"},
        "sequential": {"enabled": True, "arl0_sessions": 500, "trigger_safe_mode": False},
    }
    assert item["config"]["alerting"] == {
        "push": {
            "enabled": False,
            "min_severity": "alert",
            "telegram": {"enabled": False},
            "email": {"enabled": False},
        }
    }
    assert item["config"]["explanation"] == {"max_same_direction": 3, "max_opposing": 2}
    assert item["config"]["delivery"] == {
        "language": "vi",
        "dashboard": {
            "session_hours": 12,
            "cookie_secure": True,
            "login_max_attempts": 5,
            "login_window_minutes": 10,
            "page_size": 50,
        },
    }
    assert item["model_spec_version"] in result.stdout
    assert "history_start" in result.stdout


CHANNEL_VALUES = {
    "TELEGRAM_BOT_TOKEN": "123456789:AAFakeTokenOnlyForTests-000000000000",
    "TELEGRAM_CHAT_ID": "-1009876543210",
    "SMTP_HOST": "smtp.vidu.test",
    "SMTP_PORT": "587",
    "SMTP_USER": "nguoi-gui",
    "SMTP_PASSWORD": "mat-khau-smtp-gia",
    "ALERT_EMAIL_FROM": "bao@vidu.test",
    "ALERT_EMAIL_TO": "mot@vidu.test",
}


def turn_on(config: Path, *channels: str) -> Path:
    push = {"enabled": True, **{name: {"enabled": True} for name in channels}}
    return override(config, {"alerting": {"push": push}})


@pytest.fixture
def no_channel_variables(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in CHANNEL_VALUES:
        monkeypatch.delenv(name, raising=False)


def test_validate_names_the_missing_variables_of_an_enabled_channel(
    temp_config: Path, monkeypatch: pytest.MonkeyPatch, no_channel_variables: None
) -> None:
    turn_on(temp_config, "telegram")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", CHANNEL_VALUES["TELEGRAM_CHAT_ID"])

    result = sa("config", "validate", "--config", str(temp_config))

    assert result.exit_code == 2
    assert "TELEGRAM_BOT_TOKEN" in result.output
    # Biến đã có không bị nêu, giá trị không bao giờ được in, kênh tắt không bị đòi.
    assert "TELEGRAM_CHAT_ID" not in result.output
    assert CHANNEL_VALUES["TELEGRAM_CHAT_ID"] not in result.output
    assert "SMTP_" not in result.output


def test_validate_asks_for_nothing_while_every_channel_is_off(
    temp_config: Path, no_channel_variables: None
) -> None:
    assert sa("config", "validate", "--config", str(temp_config)).exit_code == 0


def test_the_variables_of_the_channels_are_not_read_as_configuration_keys(
    temp_config: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for name, value in CHANNEL_VALUES.items():
        monkeypatch.setenv(name, value)
    turn_on(temp_config, "telegram", "email")

    result = sa("config", "validate", "--config", str(temp_config))

    assert result.exit_code == 0, result.output
    assert not [value for value in CHANNEL_VALUES.values() if value in result.output]


@pytest.mark.parametrize("command", [("config", "validate"), ("db", "migrate")])
def test_invalid_configuration_exits_with_2(
    temp_config: Path, workdir: Path, command: tuple[str, str]
) -> None:
    override(temp_config, {"labels": {"k": -1}})

    result = sa(*command, "--config", str(temp_config))
    code, payload = sa_json(*command, "--config", str(temp_config))

    assert (result.exit_code, code) == (2, 2)
    assert "labels.k" in result.output
    assert "run_id: " in result.output
    assert payload["status"] == "failed"
    assert "labels.k" in payload["errors"][0]["message"]
    assert not (workdir / "db").exists()


def test_missing_config_file_exits_with_2(tmp_path: Path) -> None:
    result = sa("config", "validate", "--config", str(tmp_path / "nope.yaml"))

    assert result.exit_code == 2


def test_outside_a_project_directory_exits_with_2(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.chdir(tmp_path)

    result = sa("config", "validate")

    assert result.exit_code == 2
    assert "default.yaml" in result.output


def test_status_then_migrate_then_status(temp_config: Path, workdir: Path) -> None:
    config = str(temp_config)

    _, before = sa_json("db", "status", "--config", config)
    assert before["items"][0]["version"] == 0
    assert before["items"][0]["pending"] > 0
    assert not (workdir / "db").exists(), "xem trạng thái không được tạo cơ sở dữ liệu"

    code, migrated = sa_json("db", "migrate", "--config", config)
    assert code == 0
    assert migrated["items"][0]["previous_version"] == 0
    assert migrated["items"][0]["version"] == before["items"][0]["latest_version"]

    _, after = sa_json("db", "status", "--config", config)
    assert after["items"][0]["pending"] == 0
    assert sa("db", "migrate", "--config", config).exit_code == 0


def test_a_broken_database_fails_with_3(temp_config: Path, workdir: Path) -> None:
    (workdir / "db").mkdir()
    (workdir / "db" / "stock_analysis.sqlite").write_bytes(b"not a database" * 100)

    result = sa("db", "migrate", "--config", str(temp_config))
    code, payload = sa_json("db", "migrate", "--config", str(temp_config))

    assert (result.exit_code, code) == (3, 3)
    assert payload["status"] == "failed"
    assert payload["errors"][0]["message"]


def test_unknown_command_is_a_usage_error() -> None:
    assert sa("config", "explode").exit_code == 2
