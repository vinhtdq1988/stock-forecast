"""`sa db migrate` và `sa db status`."""

import logging

import typer

from stock_analysis.cli.composition import open_app
from stock_analysis.cli.output import CommandResult, ConfigOption, JsonOption, run_command

commands = typer.Typer(help="Cấu trúc bảng của cơ sở dữ liệu.", no_args_is_help=True)
logger = logging.getLogger(__name__)


@commands.command()
def migrate(config: ConfigOption = None, as_json: JsonOption = False) -> None:
    """Tạo hoặc nâng cấp các bảng."""

    def action(result: CommandResult) -> None:
        with open_app(config) as context:
            repository = context.repository
            previous = repository.schema_version()
            version = repository.migrate()
            logger.info("đã nâng cấu trúc bảng", extra={"from": previous, "to": version})
            result.items.append(
                {
                    "db_path": repository.path.as_posix(),
                    "previous_version": previous,
                    "version": version,
                }
            )
            result.lines.append(f"{repository.path}: phiên bản {previous} → {version}")

    run_command("db_migrate", as_json=as_json, action=action)


@commands.command()
def status(config: ConfigOption = None, as_json: JsonOption = False) -> None:
    """Xem phiên bản cấu trúc bảng; không tạo cơ sở dữ liệu."""

    def action(result: CommandResult) -> None:
        with open_app(config) as context:
            repository = context.repository
            version = repository.schema_version()
            latest = repository.latest_schema_version()
            result.items.append(
                {
                    "db_path": repository.path.as_posix(),
                    "exists": repository.exists(),
                    "version": version,
                    "latest_version": latest,
                    "pending": latest - version,
                }
            )
            state = "chưa tạo" if not repository.exists() else f"phiên bản {version}"
            result.lines.append(f"{repository.path}: {state}, mới nhất là {latest}")
            if latest > version:
                result.lines.append("Chạy `sa db migrate` để cập nhật.")

    run_command("db_status", as_json=as_json, action=action)


def register(app: typer.Typer) -> None:
    app.add_typer(commands, name="db")
