"""`sa indicators list`: chỉ báo, tham số mặc định và số phiên tối thiểu."""

import typer

from stock_analysis.cli.composition import open_app
from stock_analysis.cli.help_text import bilingual
from stock_analysis.cli.output import CommandResult, ConfigOption, JsonOption, run_command
from stock_analysis.registry import default_registry

commands = typer.Typer(
    help=bilingual("Xem các chỉ báo kỹ thuật.", "View the technical indicators."),
    no_args_is_help=True,
)


@commands.command(
    "list",
    help=bilingual(
        "Liệt kê chỉ báo; số phiên tối thiểu tính với tham số mặc định.",
        "List indicators; the minimum sessions are computed with default parameters.",
    ),
)
def list_indicators(config: ConfigOption = None, as_json: JsonOption = False) -> None:
    """Liệt kê chỉ báo; số phiên tối thiểu tính với tham số mặc định."""

    def action(result: CommandResult) -> None:
        with open_app(config):
            for entry in default_registry.entries("indicator"):
                definition = entry.factory
                min_sessions = definition.min_lookback(definition.defaults)
                result.items.append(
                    {
                        "id": entry.id,
                        "version": entry.version,
                        "source": entry.origin,
                        "inputs": list(definition.inputs),
                        "outputs": list(definition.outputs),
                        "defaults": dict(definition.defaults),
                        "min_sessions": min_sessions,
                    }
                )
                defaults = ", ".join(f"{k}={v}" for k, v in definition.defaults.items())
                result.lines.append(
                    f"{entry.id:<18} v{entry.version:<3} {defaults or '(không tham số)':<28} "
                    f"cần {min_sessions} phiên  {entry.origin}"
                )

    run_command("indicators_list", as_json=as_json, action=action)


def register(app: typer.Typer) -> None:
    app.add_typer(commands, name="indicators")
