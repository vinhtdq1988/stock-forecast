"""`sa config validate` và `sa config show`."""

import logging

import typer
import yaml

from stock_analysis.cli.composition import open_app
from stock_analysis.cli.help_text import bilingual
from stock_analysis.cli.output import CommandResult, ConfigOption, JsonOption, run_command
from stock_analysis.config.version import snapshot

commands = typer.Typer(
    help=bilingual("Kiểm tra và xem cấu hình.", "Validate and view the configuration."),
    no_args_is_help=True,
)
logger = logging.getLogger(__name__)


@commands.command(
    help=bilingual(
        "Kiểm tra cấu hình; lỗi nêu đường dẫn khóa và lý do.",
        "Validate the configuration; errors name the key path and the reason.",
    )
)
def validate(config: ConfigOption = None, as_json: JsonOption = False) -> None:
    """Kiểm tra cấu hình; lỗi nêu đường dẫn khóa và lý do."""

    def action(result: CommandResult) -> None:
        with open_app(config) as context:
            context.check_notifiers()
            version = context.config_version
            logger.info("cấu hình hợp lệ", extra={"config_version": version})
            result.items.append({"valid": True, "config_version": version})
            result.lines.append(f"Cấu hình hợp lệ (config_version {version}).")

    run_command("config_validate", as_json=as_json, action=action)


@commands.command(
    help=bilingual(
        "In cấu hình đã hợp nhất và hai mã phiên bản; bí mật bị bỏ.",
        "Print the merged configuration and its two version ids; secrets are left out.",
    )
)
def show(config: ConfigOption = None, as_json: JsonOption = False) -> None:
    """In cấu hình đã hợp nhất và hai mã phiên bản; bí mật bị bỏ."""

    def action(result: CommandResult) -> None:
        with open_app(config) as context:
            data = snapshot(context.config, context.files)
            del data["files"]
            item = {
                "config_version": context.config_version,
                "model_spec_version": context.model_spec_version,
                "config": data,
            }
            result.items.append(item)
            result.lines.append(yaml.safe_dump(data, allow_unicode=True, sort_keys=False).rstrip())
            result.lines.append(f"config_version: {item['config_version']}")
            result.lines.append(f"model_spec_version: {item['model_spec_version']}")

    run_command("config_show", as_json=as_json, action=action)


def register(app: typer.Typer) -> None:
    app.add_typer(commands, name="config")
