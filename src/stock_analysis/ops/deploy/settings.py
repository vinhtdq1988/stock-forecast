"""Thông tin đăng nhập máy chủ: `STOCK_IP`, `STOCK_USER`, `STOCK_PASS` (chỉ từ biến môi trường).

Ba giá trị được đăng ký với bộ che bí mật ngay khi đọc, nên nếu chúng lọt vào một thông báo lỗi
của thư viện SSH thì vẫn bị che trước khi ra màn hình hay vào log (FR-009).
"""

from collections.abc import Mapping
from dataclasses import dataclass, field

from stock_analysis.core.errors import ConfigError
from stock_analysis.logging_setup import register_secret_value

HOST_VARIABLE = "STOCK_IP"
USER_VARIABLE = "STOCK_USER"
PASSWORD_VARIABLE = "STOCK_PASS"
VARIABLES = (HOST_VARIABLE, USER_VARIABLE, PASSWORD_VARIABLE)


@dataclass(frozen=True)
class DeploySettings:
    """Nơi đích. `repr` không có giá trị nào, để không lộ khi in nhầm."""

    host: str = field(repr=False)
    user: str = field(repr=False)
    password: str = field(repr=False)

    def __str__(self) -> str:
        return "DeploySettings(...)"


def read_settings(environ: Mapping[str, str]) -> DeploySettings:
    """Đọc ba biến. Thiếu hoặc trống thì dừng và nêu **tên** biến, không nêu giá trị."""
    values = {name: environ.get(name, "").strip() for name in VARIABLES}
    missing = [name for name, value in values.items() if not value]
    if missing:
        raise ConfigError(
            f"Thiếu biến môi trường: {', '.join(missing)}. "
            "Đặt chúng ở máy này (không ghi vào file) rồi chạy lại"
        )
    for value in values.values():
        register_secret_value(value)
    return DeploySettings(
        host=values[HOST_VARIABLE],
        user=values[USER_VARIABLE],
        password=environ[PASSWORD_VARIABLE],
    )
