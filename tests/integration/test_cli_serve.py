"""`sa serve`: thiếu biến thì dừng, chỉ nghe máy này theo mặc định, kho chỉ đọc."""

from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Any

import pytest
import yaml
from typer.testing import CliRunner

from stock_analysis.cli.app import app
from stock_analysis.cli.commands import serve
from stock_analysis.web.settings import NO_LOGIN_VARIABLE, REQUIRED_VARIABLES
from tests.helpers.web_world import API_KEY_HASH, PASSWORD_HASH, SECRET, USER

VALUES = {
    "DASHBOARD_USER": USER,
    "DASHBOARD_PASSWORD_HASH": PASSWORD_HASH,
    "DASHBOARD_SESSION_SECRET": SECRET,
    "API_KEY_HASH": API_KEY_HASH,
}


class Started:
    """Thay `uvicorn.run`: ghi lại cách máy chủ được khởi động."""

    def __init__(self) -> None:
        self.app: Any = None
        self.options: dict[str, Any] = {}

    def __call__(self, application: Any, **options: Any) -> None:
        self.app, self.options = application, options


@pytest.fixture
def started(monkeypatch: pytest.MonkeyPatch, fixed_clock: Callable[[datetime], None]) -> Started:
    found = Started()
    monkeypatch.setattr(serve, "run_server", found)
    for name in (*REQUIRED_VARIABLES, NO_LOGIN_VARIABLE):
        monkeypatch.delenv(name, raising=False)
    return found


def run(temp_config: Path, *arguments: str) -> Any:
    return CliRunner().invoke(app, ["serve", "--config", str(temp_config), *arguments])


def test_the_required_variables_are_those_of_the_contract() -> None:
    assert set(REQUIRED_VARIABLES) == set(VALUES)


@pytest.mark.parametrize("missing", sorted(VALUES))
@pytest.mark.parametrize("blank", [False, True], ids=["unset", "blank"])
def test_a_missing_variable_stops_and_is_named_without_any_value(
    started: Started,
    temp_config: Path,
    monkeypatch: pytest.MonkeyPatch,
    missing: str,
    blank: bool,
) -> None:
    for name, value in VALUES.items():
        if name != missing:
            monkeypatch.setenv(name, value)
        elif blank:
            monkeypatch.setenv(name, "  ")

    done = run(temp_config)

    assert done.exit_code == 2
    assert missing in done.output
    assert not [name for name in VALUES if name != missing and name in done.output]
    assert not [value for value in VALUES.values() if value in done.output]
    assert started.app is None


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("DASHBOARD_PASSWORD_HASH", "mat-khau-tho-chua-bam"),
        ("API_KEY_HASH", "khoa-tho-chua-bam"),
        ("DASHBOARD_SESSION_SECRET", "ngan"),
    ],
)
def test_a_value_of_the_wrong_form_stops_and_is_not_shown(
    started: Started, temp_config: Path, monkeypatch: pytest.MonkeyPatch, name: str, value: str
) -> None:
    for key, good in VALUES.items():
        monkeypatch.setenv(key, good)
    monkeypatch.setenv(name, value)

    done = run(temp_config)

    assert done.exit_code == 2
    assert name in done.output
    assert value not in done.output
    assert started.app is None


@pytest.fixture
def ready(started: Started, monkeypatch: pytest.MonkeyPatch) -> Started:
    for name, value in VALUES.items():
        monkeypatch.setenv(name, value)
    return started


def test_it_listens_only_on_this_machine_by_default(ready: Started, temp_config: Path) -> None:
    done = run(temp_config)

    assert done.exit_code == 0, done.output
    assert (ready.options["host"], ready.options["port"]) == ("127.0.0.1", 8000)
    assert ready.options["proxy_headers"] is False
    assert ready.options["server_header"] is False


def test_host_port_and_proxy_can_be_chosen(ready: Started, temp_config: Path) -> None:
    done = run(temp_config, "--host", "0.0.0.0", "--port", "9000", "--behind-proxy")

    assert done.exit_code == 0, done.output
    assert (ready.options["host"], ready.options["port"]) == ("0.0.0.0", 9000)
    assert ready.options["proxy_headers"] is True
    assert ready.options["forwarded_allow_ips"] == "*"


def test_it_never_creates_the_database(ready: Started, temp_config: Path, workdir: Path) -> None:
    done = run(temp_config)

    assert done.exit_code == 0, done.output
    assert not (workdir / "db").exists()


def test_it_logs_apart_from_the_pipeline(ready: Started, temp_config: Path, workdir: Path) -> None:
    """Hai tiến trình không được xoay vòng cùng một file log."""
    run(temp_config)

    assert (workdir / "logs" / "web" / "stock_analysis.jsonl").is_file()
    assert not (workdir / "logs" / "stock_analysis.jsonl").exists()


def test_it_starts_without_the_variables_of_the_enabled_channels(
    ready: Started, temp_config: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Dịch vụ web không được nhận bí mật của kênh gửi, nên không được đòi chúng."""
    for name in ("TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID", "SMTP_HOST", "SMTP_PASSWORD"):
        monkeypatch.delenv(name, raising=False)
    data = yaml.safe_load(temp_config.read_text(encoding="utf-8"))
    on = {"enabled": True}
    data["alerting"] = {"push": {**on, "telegram": on, "email": on}}
    temp_config.write_text(yaml.safe_dump(data), encoding="utf-8")

    done = run(temp_config)

    assert done.exit_code == 0, done.output
    assert ready.app is not None


def test_the_login_is_off_only_when_asked_for(
    started: Started, temp_config: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DASHBOARD_NO_LOGIN", "1")

    done = run(temp_config)

    assert done.exit_code == 0, done.output
    assert started.app is not None


@pytest.mark.parametrize("value", ["0", "yes", "true"])
def test_any_other_value_never_turns_the_login_off(
    started: Started, temp_config: Path, monkeypatch: pytest.MonkeyPatch, value: str
) -> None:
    monkeypatch.setenv("DASHBOARD_NO_LOGIN", value)

    assert run(temp_config).exit_code == 2
    assert started.app is None
