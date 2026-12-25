"""`sa auth`: tạo bản băm mật khẩu và khóa API cho dashboard. Không ghi file hay log nào."""

import typer

from stock_analysis.cli.help_text import bilingual
from stock_analysis.cli.output import CommandResult, JsonOption, run_command
from stock_analysis.core.errors import ConfigError
from stock_analysis.web.auth import hash_password, new_api_key
from stock_analysis.web.settings import API_KEY_HASH_VARIABLE, PASSWORD_HASH_VARIABLE

MIN_PASSWORD_CHARACTERS = 12

commands = typer.Typer(
    help=bilingual(
        "Tạo thông tin đăng nhập cho dashboard.", "Create credentials for the dashboard."
    ),
    no_args_is_help=True,
)


def _assignment(name: str, value: str) -> str:
    """Dòng để chép; nháy đơn vì bản băm có ký tự `$`."""
    return f"{name}='{value}'"


@commands.command(
    "hash-password",
    help=bilingual(
        "Nhập mật khẩu (không hiện trên màn hình) và in bản băm của nó.",
        "Type a password (hidden) and print its hash.",
    ),
)
def hash_password_command(as_json: JsonOption = False) -> None:
    """Nhập mật khẩu ẩn, in bản băm."""

    def action(result: CommandResult) -> None:
        password = typer.prompt("Mật khẩu", hide_input=True, confirmation_prompt=True, err=True)
        if len(password) < MIN_PASSWORD_CHARACTERS:
            raise ConfigError(f"Mật khẩu cần ít nhất {MIN_PASSWORD_CHARACTERS} ký tự")
        hashed = hash_password(password)
        result.items.append({"password_hash": hashed})
        result.lines.append(_assignment(PASSWORD_HASH_VARIABLE, hashed))

    run_command("auth_hash_password", as_json=as_json, action=action)


@commands.command(
    "new-api-key",
    help=bilingual(
        "Tạo khóa API mới; khóa chỉ hiện một lần.", "Create an API key; it is shown only once."
    ),
)
def new_api_key_command(as_json: JsonOption = False) -> None:
    """Tạo khóa API, in khóa một lần cùng bản băm."""

    def action(result: CommandResult) -> None:
        key = new_api_key()
        hashed = hash_password(key)
        result.items.append({"api_key": key, "api_key_hash": hashed})
        result.lines += [
            f"Khóa API (chỉ hiện lần này, hãy cất ngay): {key}",
            _assignment(API_KEY_HASH_VARIABLE, hashed),
        ]

    run_command("auth_new_api_key", as_json=as_json, action=action)


def register(app: typer.Typer) -> None:
    app.add_typer(commands, name="auth")
