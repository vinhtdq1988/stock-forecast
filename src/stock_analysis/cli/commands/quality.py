"""`sa quality`: kiểm tra chất lượng dữ liệu và ghi báo cáo."""

from datetime import datetime
from typing import Annotated

import typer

from stock_analysis.cli.composition import open_app
from stock_analysis.cli.help_text import bilingual
from stock_analysis.cli.output import (
    CommandResult,
    ConfigOption,
    ErrorItem,
    JsonOption,
    SymbolsOption,
    parse_symbols,
    run_command,
)
from stock_analysis.pipeline.quality import QualityResult, run_quality


def _counted(issues: dict[str, int]) -> str:
    return ", ".join(f"{rule} {count}" for rule, count in issues.items()) or "không có vấn đề"


def fill_result(result: CommandResult, report: QualityResult) -> None:
    """Đổi kết quả kiểm tra thành kết quả của lệnh."""
    result.status = report.status
    for item in report.symbols:
        result.items.append({"symbol": item.symbol, "issues": item.issues, "skipped": item.skipped})
        if item.error is not None:
            result.errors.append(
                ErrorItem(f"{item.symbol}: {item.error}", symbol=item.symbol, step="quality")
            )
            continue
        result.lines.append(f"{item.symbol:<8} {_counted(item.issues)}")
        result.lines += [f"         bỏ qua: {reason}" for reason in item.skipped]
    result.lines += [f"{code:<8} {_counted(found)}" for code, found in report.indices.items()]
    result.lines += [f"cảnh báo: {warning}" for warning in report.warnings]
    result.lines.append(f"Báo cáo: {report.report_path}")


def quality(
    symbols: SymbolsOption = "all",
    date_from: Annotated[
        datetime | None,
        typer.Option(
            "--from", formats=["%Y-%m-%d"], help=bilingual("Từ ngày.", "Start date (YYYY-MM-DD).")
        ),
    ] = None,
    date_to: Annotated[
        datetime | None,
        typer.Option(
            "--to", formats=["%Y-%m-%d"], help=bilingual("Đến ngày.", "End date (YYYY-MM-DD).")
        ),
    ] = None,
    config: ConfigOption = None,
    as_json: JsonOption = False,
) -> None:
    """Kiểm tra chất lượng dữ liệu và ghi báo cáo."""

    def action(result: CommandResult) -> None:
        with open_app(config) as context:
            context.repository.migrate()
            report = run_quality(
                context.action_sources(),
                repository=context.repository,
                config=context.config,
                calendar=context.calendar,
                clock=context.clock,
                reports_dir=context.reports_dir,
                symbols=parse_symbols(symbols),
                date_from=None if date_from is None else date_from.date(),
                date_to=None if date_to is None else date_to.date(),
            )
            fill_result(result, report)

    run_command("quality", as_json=as_json, action=action)


def register(app: typer.Typer) -> None:
    app.command(
        help=bilingual(
            "Kiểm tra chất lượng dữ liệu và ghi báo cáo.",
            "Check data quality and write a report.",
        )
    )(quality)
