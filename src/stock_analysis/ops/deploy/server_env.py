"""Nội dung file `.env` trên máy chủ: gộp giá trị mới với giá trị đã có, và bật dashboard.

Toàn bộ là hàm thuần. Dòng của biến không được đặt lần này giữ nguyên từng ký tự, nên khóa do
người vận hành tự thêm (ví dụ khóa API của nguồn dữ liệu) không bị mất khi cài lại.
"""

import re
import secrets
from collections.abc import Mapping
from dataclasses import dataclass

from stock_analysis.ops.deploy.remote import DeployError

USER_VARIABLE = "DASHBOARD_USER"
PASSWORD_HASH_VARIABLE = "DASHBOARD_PASSWORD_HASH"
API_KEY_HASH_VARIABLE = "API_KEY_HASH"
SESSION_SECRET_VARIABLE = "DASHBOARD_SESSION_SECRET"
NO_LOGIN_VARIABLE = "DASHBOARD_NO_LOGIN"
PORT_VARIABLE = "DASHBOARD_PORT"
DOMAIN_VARIABLE = "DASHBOARD_DOMAIN"
PROFILES_VARIABLE = "COMPOSE_PROFILES"
# Giá trị không phải bí mật: che chúng chỉ làm thông báo khó đọc.
PUBLIC_VARIABLES = frozenset({NO_LOGIN_VARIABLE, PORT_VARIABLE, PROFILES_VARIABLE})
CREDENTIALS = (USER_VARIABLE, PASSWORD_HASH_VARIABLE, API_KEY_HASH_VARIABLE)

WEB_SERVICE, PROXY_SERVICE = "web", "proxy"
WEB_PORT = 8000
DEFAULT_PUBLIC_PORT = 8443
_PROFILES = {WEB_SERVICE: "dashboard", PROXY_SERVICE: "dashboard-public"}

_VARIABLE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_LINE = re.compile(r"^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=(.*)$")


def env_text(values: Mapping[str, str]) -> str:
    """Nội dung `.env`. Giá trị đặt trong nháy đơn để Docker Compose không diễn giải `$`."""
    lines = []
    for name, value in values.items():
        if not _VARIABLE.fullmatch(name):
            raise DeployError(f"Tên biến không hợp lệ: {name}")
        if "'" in value or "\n" in value or "\r" in value:
            raise DeployError(
                f"Giá trị của {name} có dấu nháy đơn hoặc xuống dòng nên không ghi an toàn được "
                "vào .env; hãy đổi giá trị"
            )
        lines.append(f"{name}='{value}'\n")
    return "".join(lines)


def parse_env(text: str) -> dict[str, str]:
    """Các biến trong `.env`, bỏ dấu nháy bao ngoài."""
    found = {}
    for line in text.splitlines():
        if match := _LINE.match(line):
            value = match.group(2).strip()
            if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
                value = value[1:-1]
            found[match.group(1)] = value
    return found


@dataclass(frozen=True)
class ServerEnv:
    """`text`: nội dung mới của `.env`. `services`: các service của dashboard phải chạy."""

    text: str
    services: tuple[str, ...]


def dashboard_services(values: Mapping[str, str]) -> tuple[str, ...]:
    """Service của dashboard phải chạy với các biến này. Chỉ có một phần thông tin đăng nhập, hoặc
    muốn mở cổng mà chưa có thông tin đăng nhập, thì dừng và nêu tên biến thiếu.

    Không cần đăng nhập (`DASHBOARD_NO_LOGIN=1`) chỉ được khi không mở cổng nào ra ngoài."""
    port, domain = values.get(PORT_VARIABLE, ""), values.get(DOMAIN_VARIABLE, "")
    no_login = values.get(NO_LOGIN_VARIABLE, "")
    if no_login not in ("", "0", "1"):
        raise DeployError(f"{NO_LOGIN_VARIABLE} chỉ nhận 0 hoặc 1")
    if no_login == "1":
        if port or domain:
            raise DeployError(
                f"{NO_LOGIN_VARIABLE}=1 không dùng cùng {PORT_VARIABLE} hoặc {DOMAIN_VARIABLE}: "
                "dashboard mở ra ngoài phải có đăng nhập"
            )
        return (WEB_SERVICE,)
    missing = [name for name in CREDENTIALS if not values.get(name)]
    if len(missing) == len(CREDENTIALS) and not port and not domain:
        return ()
    if missing:
        raise DeployError(f"Chưa đủ biến để bật dashboard, còn thiếu: {', '.join(missing)}")
    if port and not (port.isdigit() and 1 <= int(port) <= 65535):
        raise DeployError(f"{PORT_VARIABLE} phải là số từ 1 đến 65535")
    if domain and port != "443":
        raise DeployError(
            f"{DOMAIN_VARIABLE} cần {PORT_VARIABLE}=443: nơi cấp chứng chỉ gọi vào cổng 443"
        )
    return (WEB_SERVICE, PROXY_SERVICE) if port else (WEB_SERVICE,)


def dashboard_ports(values: Mapping[str, str]) -> tuple[int, ...]:
    """Các cổng của máy chủ mà dashboard sẽ dùng."""
    services = dashboard_services(values)
    ports = [WEB_PORT] if WEB_SERVICE in services else []
    if PROXY_SERVICE in services:
        ports.append(int(values[PORT_VARIABLE]))
    return tuple(ports)


def merge_env(existing: str, values: Mapping[str, str]) -> ServerEnv:
    """`.env` mới từ nội dung đang có và các giá trị đặt lần này (giá trị mới thắng).

    Khóa ký phiên được tạo một lần rồi giữ: đổi nó thì mọi người đang đăng nhập bị đăng xuất.
    """
    current = parse_env(existing)
    wanted = dict(values)
    combined = {**current, **wanted}
    services = dashboard_services(combined)
    needs_login = services and combined.get(NO_LOGIN_VARIABLE) != "1"
    if needs_login and not combined.get(SESSION_SECRET_VARIABLE):
        wanted[SESSION_SECRET_VARIABLE] = secrets.token_urlsafe(48)
    profiles = ",".join(_PROFILES[name] for name in services)
    if profiles != current.get(PROFILES_VARIABLE, ""):
        wanted[PROFILES_VARIABLE] = profiles

    changed = {name: value for name, value in wanted.items() if current.get(name) != value}
    if not changed:
        return ServerEnv(existing, services)
    kept = [
        line
        for line in existing.splitlines()
        if not ((match := _LINE.match(line)) and match.group(1) in changed)
    ]
    head = "".join(f"{line}\n" for line in kept)
    return ServerEnv(head + env_text(changed), services)
