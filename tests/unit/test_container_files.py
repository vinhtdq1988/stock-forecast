"""Kiểm tĩnh các file container, không cần Docker: user không phải root, chỉ phụ thuộc chạy (không
`paramiko`), không để lọt dữ liệu và bí mật vào image, compose có giới hạn và tự khởi động lại."""

import re
from pathlib import Path
from typing import Any

import pytest
import yaml

from stock_analysis.web.settings import NO_LOGIN_VARIABLE, REQUIRED_VARIABLES
from tests.helpers.pipeline_world import ROOT

GIB = 1024**3
SECRET_VALUE = re.compile(r"(password|passwd|pass|secret|token)\s*[:=]\s*\S+", re.IGNORECASE)


def instructions(text: str) -> list[tuple[str, str]]:
    """Các lệnh của Dockerfile (đã nối dòng `\\`), bỏ dòng chú thích: `(TÊN, phần còn lại)`."""
    joined = re.sub(r"\\\s*\n", " ", text)
    found = []
    for line in joined.splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            name, _, rest = line.partition(" ")
            found.append((name.upper(), rest.strip()))
    return found


@pytest.fixture(scope="module")
def dockerfile() -> list[tuple[str, str]]:
    return instructions((ROOT / "Dockerfile").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def compose() -> dict[str, Any]:
    loaded = yaml.safe_load((ROOT / "docker-compose.yml").read_text(encoding="utf-8"))
    assert isinstance(loaded, dict)
    return loaded


def memory_bytes(text: str) -> int:
    match = re.fullmatch(r"(\d+(?:\.\d+)?)\s*([kmg]?)b?", str(text).strip().lower())
    assert match, f"không đọc được giới hạn bộ nhớ {text!r}"
    unit = {"": 1, "k": 1024, "m": 1024**2, "g": GIB}[match.group(2)]
    return int(float(match.group(1)) * unit)


# --- Dockerfile --------------------------------------------------------------------------------


def test_the_image_starts_from_python_313_slim(dockerfile: list[tuple[str, str]]) -> None:
    bases = [rest for name, rest in dockerfile if name == "FROM"]

    assert bases
    assert all(
        base.split()[0].startswith(("python:3.13-slim", "ghcr.io/astral-sh/uv")) for base in bases
    )
    assert any(base.startswith("python:3.13-slim") for base in bases)


def test_the_process_does_not_run_as_root(dockerfile: list[tuple[str, str]]) -> None:
    users = [rest for name, rest in dockerfile if name == "USER"]

    assert users
    assert users[-1].split(":")[0] not in {"root", "0"}


def test_dependencies_are_installed_from_the_lock_without_the_deploy_group(
    dockerfile: list[tuple[str, str]],
) -> None:
    commands = [rest for name, rest in dockerfile if name == "RUN"]

    syncs = [command for command in commands if "uv sync" in command]
    assert syncs
    assert all("--locked" in sync and "--no-default-groups" in sync for sync in syncs)


def test_the_image_has_no_paramiko_and_no_deploy_tool(dockerfile: list[tuple[str, str]]) -> None:
    text = "\n".join(f"{name} {rest}" for name, rest in dockerfile).lower()

    assert "paramiko" not in text
    assert "deploy.py" not in text


def test_the_image_installs_restic(dockerfile: list[tuple[str, str]]) -> None:
    text = " ".join(rest for name, rest in dockerfile if name == "RUN")

    assert re.search(r"\brestic\b", text)


def test_the_container_checks_the_age_of_the_heartbeat(dockerfile: list[tuple[str, str]]) -> None:
    checks = [rest for name, rest in dockerfile if name == "HEALTHCHECK"]

    assert len(checks) == 1
    assert "loop.heartbeat" in checks[0]


def test_the_timezone_is_vietnam(dockerfile: list[tuple[str, str]]) -> None:
    environment = " ".join(rest for name, rest in dockerfile if name == "ENV")

    assert re.search(r"\bTZ[= ]\"?Asia/Ho_Chi_Minh", environment)


def test_the_default_command_is_the_loop(dockerfile: list[tuple[str, str]]) -> None:
    starts = [rest for name, rest in dockerfile if name in {"CMD", "ENTRYPOINT"}]

    assert starts
    assert "loop" in starts[-1]


def test_the_dockerfile_holds_no_secret_value(dockerfile: list[tuple[str, str]]) -> None:
    text = "\n".join(f"{name} {rest}" for name, rest in dockerfile)

    assert not SECRET_VALUE.search(text)


# --- .dockerignore -----------------------------------------------------------------------------


@pytest.mark.parametrize("entry", ["data", ".env", ".venv", ".git", "secrets"])
def test_dockerignore_keeps_data_and_secrets_out_of_the_image(entry: str) -> None:
    lines = {
        line.strip().strip("/").removesuffix("/**")
        for line in (ROOT / ".dockerignore").read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.startswith("#")
    }

    assert entry in lines


# --- docker-compose.yml ------------------------------------------------------------------------


def app_service(compose: dict[str, Any]) -> dict[str, Any]:
    service = compose["services"]["app"]
    assert isinstance(service, dict)
    return service


def test_compose_restarts_the_app_unless_stopped(compose: dict[str, Any]) -> None:
    assert app_service(compose)["restart"] == "unless-stopped"


def test_compose_runs_the_loop(compose: dict[str, Any]) -> None:
    command = app_service(compose).get("command")

    assert command is not None
    assert "loop" in (command if isinstance(command, str) else " ".join(command))


def test_compose_limits_memory_below_4_gib(compose: dict[str, Any]) -> None:
    service = app_service(compose)
    limit = service.get("mem_limit") or service["deploy"]["resources"]["limits"]["memory"]

    assert 0 < memory_bytes(limit) < 4 * GIB


def test_compose_reads_secrets_from_the_env_file_only(compose: dict[str, Any]) -> None:
    service = app_service(compose)

    assert service["env_file"] in (".env", [".env"])
    assert "environment" not in service or not SECRET_VALUE.search(str(service["environment"]))


def test_compose_mounts_data_and_config_from_the_server_directory(compose: dict[str, Any]) -> None:
    volumes = [str(volume) for volume in app_service(compose)["volumes"]]

    assert any(v.startswith("/opt/stock-analysis/data:") for v in volumes)
    assert any(v.startswith("/opt/stock-analysis/config:") for v in volumes)


def service(compose: dict[str, Any], name: str) -> dict[str, Any]:
    found = compose["services"][name]
    assert isinstance(found, dict)
    return found


def test_the_dashboard_runs_only_when_its_profile_is_on(compose: dict[str, Any]) -> None:
    assert "profiles" not in app_service(compose)
    assert service(compose, "web")["profiles"] == ["dashboard"]
    assert service(compose, "proxy")["profiles"] == ["dashboard-public"]


def test_the_web_service_is_reachable_only_from_the_server_itself(compose: dict[str, Any]) -> None:
    web = service(compose, "web")

    assert web["ports"] == ["127.0.0.1:8000:8000"]
    assert web["command"][:2] == ["sa", "serve"]
    assert "--behind-proxy" in web["command"]
    assert "/healthz" in str(web["healthcheck"]["test"])


def test_only_the_web_service_joins_the_shared_network_under_its_own_name(
    compose: dict[str, Any],
) -> None:
    assert compose["networks"] == {"edge": {"external": True}}
    assert service(compose, "web")["networks"] == {
        "default": None,
        "edge": {"aliases": ["stock-web"]},
    }
    for name in ("app", "proxy"):
        assert "networks" not in service(compose, name)


def test_the_web_service_gets_only_its_own_variables_by_name(compose: dict[str, Any]) -> None:
    web = service(compose, "web")

    assert "env_file" not in web
    assert set(web["environment"]) == {*REQUIRED_VARIABLES, NO_LOGIN_VARIABLE}


NOTIFIER_VARIABLES = {
    "TELEGRAM_BOT_TOKEN",
    "TELEGRAM_CHAT_ID",
    "SMTP_HOST",
    "SMTP_PORT",
    "SMTP_USER",
    "SMTP_PASSWORD",
    "ALERT_EMAIL_FROM",
    "ALERT_EMAIL_TO",
}


def test_the_variables_of_the_channels_are_named_but_left_empty() -> None:
    text = (ROOT / "deploy" / "server.env.example").read_text(encoding="utf-8")
    values = dict(
        line.split("=", 1) for line in text.splitlines() if "=" in line and line[0] != "#"
    )

    assert values.keys() >= NOTIFIER_VARIABLES
    assert not [name for name in NOTIFIER_VARIABLES if values[name].strip()]


def test_the_web_service_never_gets_the_variables_of_the_channels(compose: dict[str, Any]) -> None:
    web = service(compose, "web")

    assert "env_file" not in web
    assert not NOTIFIER_VARIABLES & set(web["environment"])


def test_only_the_proxy_opens_a_port_to_the_outside(compose: dict[str, Any]) -> None:
    public = [
        name
        for name, item in compose["services"].items()
        if any(not str(port).startswith("127.0.0.1:") for port in item.get("ports", []))
    ]

    assert public == ["proxy"]
    assert service(compose, "proxy")["ports"] == ["${DASHBOARD_PORT:-8443}:8443"]


def test_every_dashboard_service_has_a_small_memory_limit(compose: dict[str, Any]) -> None:
    for name in ("web", "proxy"):
        assert memory_bytes(service(compose, name)["mem_limit"]) <= GIB // 2


def test_the_proxy_image_is_pinned(compose: dict[str, Any]) -> None:
    assert re.fullmatch(r"caddy:\d+\.\d+\.\d+-alpine", service(compose, "proxy")["image"])


def test_the_caddyfile_uses_tls_and_forwards_to_the_web_service() -> None:
    text = (ROOT / "deploy" / "Caddyfile").read_text(encoding="utf-8")

    assert "tls internal" in text
    assert "reverse_proxy web:8000" in text
    assert "http://" not in text
    assert not SECRET_VALUE.search(text)


def test_compose_holds_no_secret_value() -> None:
    text = (ROOT / "docker-compose.yml").read_text(encoding="utf-8")

    assert not SECRET_VALUE.search(text)


def test_the_files_exist() -> None:
    for name in ("Dockerfile", ".dockerignore", "docker-compose.yml"):
        assert Path(ROOT / name).is_file(), name
