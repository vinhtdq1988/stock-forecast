"""Thông tin đăng nhập của dashboard, chỉ đọc từ biến môi trường (`contracts/dashboard.md`).

Thiếu biến nào thì dừng và chỉ nêu **tên** biến. Muốn chạy không cần đăng nhập thì phải nói rõ bằng
`DASHBOARD_NO_LOGIN=1`; khi đó dashboard chỉ trả lời địa chỉ của chính máy này (`localhost`).
"""

from collections.abc import Mapping
from dataclasses import dataclass, field

from stock_analysis.core.errors import ConfigError
from stock_analysis.logging_setup import register_secret_value
from stock_analysis.web.auth import is_hash

USER_VARIABLE = "DASHBOARD_USER"
PASSWORD_HASH_VARIABLE = "DASHBOARD_PASSWORD_HASH"
SESSION_SECRET_VARIABLE = "DASHBOARD_SESSION_SECRET"
API_KEY_HASH_VARIABLE = "API_KEY_HASH"
NO_LOGIN_VARIABLE = "DASHBOARD_NO_LOGIN"
REQUIRED_VARIABLES = (
    USER_VARIABLE,
    PASSWORD_HASH_VARIABLE,
    SESSION_SECRET_VARIABLE,
    API_KEY_HASH_VARIABLE,
)
MIN_SECRET_CHARACTERS = 32


@dataclass(frozen=True)
class DashboardCredentials:
    """Một người dùng và một khóa API. `repr` không có giá trị nào, để không lộ khi in nhầm."""

    user: str = field(repr=False)
    password_hash: str = field(repr=False)
    session_secret: str = field(repr=False)
    api_key_hash: str = field(repr=False)


def read_credentials(environ: Mapping[str, str]) -> DashboardCredentials | None:
    """Đọc và kiểm dạng của bốn biến; mọi lỗi chỉ nêu tên biến. `None`: chạy không đăng nhập."""
    no_login = environ.get(NO_LOGIN_VARIABLE, "").strip()
    if no_login == "1":
        return None
    if no_login not in ("", "0"):
        raise ConfigError(f"{NO_LOGIN_VARIABLE} chỉ nhận 0 hoặc 1")
    values = {name: environ.get(name, "").strip() for name in REQUIRED_VARIABLES}
    missing = [name for name, value in values.items() if not value]
    if missing:
        raise ConfigError(
            f"Thiếu biến môi trường: {', '.join(missing)}. "
            "Xem mục Dashboard trong docs/operations.md"
        )
    for name in REQUIRED_VARIABLES[1:]:
        register_secret_value(values[name])
    for name, command in (
        (PASSWORD_HASH_VARIABLE, "sa auth hash-password"),
        (API_KEY_HASH_VARIABLE, "sa auth new-api-key"),
    ):
        if not is_hash(values[name]):
            raise ConfigError(f"{name} không phải bản băm hợp lệ. Tạo lại bằng `{command}`")
    if len(values[SESSION_SECRET_VARIABLE]) < MIN_SECRET_CHARACTERS:
        raise ConfigError(
            f"{SESSION_SECRET_VARIABLE} quá ngắn: cần ít nhất {MIN_SECRET_CHARACTERS} ký tự "
            "ngẫu nhiên"
        )
    return DashboardCredentials(
        user=values[USER_VARIABLE],
        password_hash=values[PASSWORD_HASH_VARIABLE],
        session_secret=values[SESSION_SECRET_VARIABLE],
        api_key_hash=values[API_KEY_HASH_VARIABLE],
    )
