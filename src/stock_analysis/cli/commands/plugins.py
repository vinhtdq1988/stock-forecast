"""`sa plugins list`: loại, id, version, nguồn, bật hay tắt."""

from typing import Annotated, get_args

import typer

from stock_analysis.cli.composition import open_app
from stock_analysis.cli.help_text import bilingual
from stock_analysis.cli.output import CommandResult, ConfigOption, JsonOption, run_command
from stock_analysis.config.schema import AppConfig
from stock_analysis.core.errors import ConfigError
from stock_analysis.pipeline.notify import enabled_channels
from stock_analysis.registry import Kind, PluginEntry, default_registry

commands = typer.Typer(
    help=bilingual("Xem các plugin đã đăng ký.", "View the registered plugins."),
    no_args_is_help=True,
)


def _enabled(entry: PluginEntry, config: AppConfig) -> bool:
    """Cấu hình có dùng plugin này không. Chỉ báo không có công tắc: luôn dùng được."""
    if entry.kind == "analyzer":
        return any(item.enabled and item.id == entry.id for item in config.analyzers)
    if entry.kind == "aggregator":
        return entry.id == config.aggregator.id
    if entry.kind == "datasource":
        return entry.id in (config.data_source.primary, *config.data_source.fallback)
    if entry.kind == "notifier":
        return entry.id in enabled_channels(config.alerting.push)
    return True


@commands.command(
    "list",
    help=bilingual(
        "Liệt kê plugin có sẵn, plugin trong `plugins/` và plugin cài qua entry point.",
        "List built-in plugins, plugins in `plugins/` and plugins installed via entry points.",
    ),
)
def list_plugins(
    kind: Annotated[
        str | None,
        typer.Option(
            "--kind",
            help=bilingual(
                "Chỉ một loại: datasource, indicator, analyzer, aggregator, exporter, notifier.",
                "Only one kind: datasource, indicator, analyzer, aggregator, exporter, notifier.",
            ),
        ),
    ] = None,
    config: ConfigOption = None,
    as_json: JsonOption = False,
) -> None:
    """Liệt kê plugin có sẵn, plugin trong `plugins/` và plugin cài qua entry point."""

    def action(result: CommandResult) -> None:
        kinds = get_args(Kind)
        if kind is not None and kind not in kinds:
            raise ConfigError(f"Không có loại plugin “{kind}”. Các loại: {', '.join(kinds)}")
        with open_app(config) as context:
            for entry in default_registry.entries():
                if kind is not None and entry.kind != kind:
                    continue
                enabled = _enabled(entry, context.config)
                result.items.append(
                    {
                        "kind": entry.kind,
                        "id": entry.id,
                        "version": entry.version,
                        "source": entry.origin,
                        "enabled": enabled,
                    }
                )
                state = "bật" if enabled else "tắt"
                result.lines.append(
                    f"{entry.kind:<11} {entry.id:<22} {entry.version:<4} {state:<4} {entry.origin}"
                )

    run_command("plugins_list", as_json=as_json, action=action)


def register(app: typer.Typer) -> None:
    app.add_typer(commands, name="plugins")
