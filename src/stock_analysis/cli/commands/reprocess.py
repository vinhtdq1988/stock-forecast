"""`sa reprocess`: dựng lại dữ liệu từ kho thô."""

from typing import Annotated

import typer

from stock_analysis.cli.commands.ingest import fill_result
from stock_analysis.cli.composition import open_app
from stock_analysis.cli.help_text import bilingual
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
        str | None,
        typer.Option(
            "--source",
            help=bilingual(
                "Chỉ dựng lại từ file của nguồn này; mặc định dùng file của mọi nguồn đang bật.",
                "Rebuild from this source's files only; defaults to every enabled source.",
            ),
        ),
    ] = None,
    symbols: SymbolsOption = "all",
    config: ConfigOption = None,
    as_json: JsonOption = False,
) -> None:
    """Đọc lại mọi file trong kho thô và nạp lại, không gọi mạng."""

    def action(result: CommandResult) -> None:
        with open_app(config) as context:
            context.repository.migrate()
            primary = context.data_source(source)
            # Không chọn `--source`: dựng lại từ file của mọi nguồn đang bật.
            readers = (
                None
                if source
                else {item.id: item for item in [primary, *context.fallback_sources()]}
            )
            report = run_reprocess(
                source=primary,
                readers=readers,
                raw_store=context.raw_store,
                repository=context.repository,
                config=context.config,
                clock=context.clock,
                symbols=parse_symbols(symbols),
            )
            fill_result(result, report, "reprocess")

    run_command("reprocess", as_json=as_json, action=action)


def register(app: typer.Typer) -> None:
    app.command(
        help=bilingual(
            "Đọc lại mọi file trong kho thô và nạp lại, không gọi mạng.",
            "Re-read every file in the raw store and load it again; makes no network calls.",
        )
    )(reprocess)
