"""`sa reprocess`: dựng lại dữ liệu từ kho thô."""

from typing import Annotated

import typer

from stock_analysis.cli.commands.ingest import fill_result
from stock_analysis.cli.composition import open_app
from stock_analysis.cli.output import (
    CommandResult,
    ConfigOption,
    JsonOption,
    SymbolsOption,
    parse_symbols,
    run_command,
)
from stock_analysis.pipeline.reprocess import reprocess as run_reprocess


def reprocess(
    source: Annotated[
        str | None, typer.Option("--source", help="Nguồn cần dựng lại; mặc định nguồn chính.")
    ] = None,
    symbols: SymbolsOption = "all",
    config: ConfigOption = None,
    as_json: JsonOption = False,
) -> None:
    """Đọc lại mọi file trong kho thô và nạp lại, không gọi mạng."""

    def action(result: CommandResult) -> None:
        with open_app(config) as context:
            context.repository.migrate()
            report = run_reprocess(
                source=context.data_source(source),
                raw_store=context.raw_store,
                repository=context.repository,
                config=context.config,
                clock=context.clock,
                symbols=parse_symbols(symbols),
            )
            fill_result(result, report, "reprocess")

    run_command("reprocess", as_json=as_json, action=action)


def register(app: typer.Typer) -> None:
    app.command()(reprocess)
