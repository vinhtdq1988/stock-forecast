"""`sa explain --backfill`: bù giải thích song ngữ cho dự báo đã lưu mà chưa có (FR-012)."""

from typing import Annotated

import typer

from stock_analysis.cli.commands.analyze import run_with_disclaimer
from stock_analysis.cli.composition import open_app
from stock_analysis.cli.help_text import bilingual
from stock_analysis.cli.output import (
    CommandResult,
    ConfigOption,
    JsonOption,
    SymbolsOption,
    parse_symbols,
)
from stock_analysis.core.errors import ConfigError
from stock_analysis.pipeline.explain import ensure_explanations


def explain(
    backfill: Annotated[
        bool,
        typer.Option(
            "--backfill",
            help=bilingual(
                "Bù giải thích còn thiếu cho dự báo đã lưu.",
                "Fill in the missing explanations of stored forecasts.",
            ),
        ),
    ] = False,
    symbols: SymbolsOption = "all",
    config: ConfigOption = None,
    as_json: JsonOption = False,
) -> None:
    """Bù giải thích tiếng Việt và tiếng Anh cho dự báo đã lưu mà chưa có.

    Bản đã có không bao giờ bị ghi đè; bản bù được đánh dấu `backfilled` và ghi mã mẫu câu.
    """

    def action(result: CommandResult) -> None:
        if not backfill:
            raise ConfigError("Hiện chỉ có chế độ bù giải thích: hãy thêm --backfill")
        with open_app(config) as context:
            context.repository.migrate()
            summary = ensure_explanations(
                context.repository,
                context.explain_templates(),
                context.config.explanation,
                symbols=parse_symbols(symbols),
            )
        result.items.append(
            {
                "forecasts_checked": summary.forecasts_checked,
                "forecasts_filled": summary.forecasts_filled,
                "explanations_added": summary.added,
            }
        )
        result.lines.append(
            f"Đã xét {summary.forecasts_checked} dự báo, bù giải thích cho "
            f"{summary.forecasts_filled} dự báo ({summary.added} bản)"
        )

    run_with_disclaimer("explain", as_json=as_json, action=action)


def register(app: typer.Typer) -> None:
    app.command(
        name="explain",
        help=bilingual(
            "Bù giải thích tiếng Việt và tiếng Anh cho dự báo đã lưu mà chưa có. "
            "Bản đã có không bao giờ bị ghi đè; bản bù được đánh dấu `backfilled` và ghi mã "
            "mẫu câu.",
            "Fill in Vietnamese and English explanations for stored forecasts that lack them. "
            "Existing ones are never overwritten; filled ones are marked `backfilled` and "
            "record the template version.",
        ),
    )(explain)
