"""`sa adjust`: điều chỉnh giá và so với CafeF. `--suggest` chỉ liệt kê ngày chưa xác minh."""

from collections import Counter
from datetime import date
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
from stock_analysis.core.models import CorporateAction
from stock_analysis.pipeline.adjust import AdjustResult, Suggestions, run_adjust, suggest_actions
from stock_analysis.reporting.adjustment_report import load_notes


def fill_result(result: CommandResult, report: AdjustResult) -> None:
    """Đổi kết quả điều chỉnh thành kết quả của lệnh."""
    result.status = report.status
    for item in report.symbols:
        mismatches = Counter(m.kind for m in item.mismatches)
        result.items.append(
            {
                "symbol": item.symbol,
                "sessions": item.sessions,
                "verified": item.verified,
                "unverified": item.unverified,
                "mismatches": dict(mismatches),
                "price_jumps": len(item.jumps),
                "skipped": item.skipped,
            }
        )
        if item.error is not None:
            result.errors.append(
                ErrorItem(f"{item.symbol}: {item.error}", symbol=item.symbol, step="adjust")
            )
        elif item.skipped:
            result.lines.append(f"{item.symbol:<8} bỏ qua: {'; '.join(item.skipped)}")
        else:
            result.lines.append(
                f"{item.symbol:<8} ngày sự kiện: đã xác minh {item.verified}, "
                f"chưa xác minh {item.unverified}; lệch giá {mismatches['price_mismatch']}, "
                f"thiếu phiên {mismatches['missing_day']}, nhảy giá còn lại {len(item.jumps)}"
            )
    result.lines += [f"cảnh báo: {warning}" for warning in report.warnings]
    result.lines.append(f"Báo cáo: {report.report_path}")


def fill_suggestions(result: CommandResult, found: Suggestions) -> None:
    """Một dòng cho mỗi mã và ngày."""
    days: dict[tuple[str, date], list[CorporateAction]] = {}
    for action in found.actions:
        days.setdefault((action.symbol, action.ex_date), []).append(action)
    for (symbol, day), actions in sorted(days.items()):
        types = [action.type for action in actions]
        factor = next((a.factor for a in actions if a.factor is not None), None)
        result.items.append(
            {"symbol": symbol, "ex_date": day.isoformat(), "types": types, "factor": factor}
        )
        detail = "" if factor is None else f"  hệ số {factor:.6f}"
        result.lines.append(f"{symbol:<8} {day}  {', '.join(types)}{detail}")
    result.lines += [f"cảnh báo: {warning}" for warning in found.warnings]
    result.lines.append(f"{len(days)} ngày chưa xác minh")


def adjust(
    symbols: SymbolsOption = "all",
    suggest: Annotated[
        bool,
        typer.Option(
            "--suggest",
            help=bilingual(
                "Chỉ liệt kê ngày sự kiện chưa xác minh, không ghi gì.",
                "Only list unverified event dates; writes nothing.",
            ),
        ),
    ] = False,
    config: ConfigOption = None,
    as_json: JsonOption = False,
) -> None:
    """Điều chỉnh giá theo sự kiện doanh nghiệp và so với CafeF."""

    def action(result: CommandResult) -> None:
        with open_app(config) as context:
            if suggest:
                found = suggest_actions(
                    context.action_sources(),
                    repository=context.repository,
                    config=context.config,
                    calendar=context.calendar,
                    clock=context.clock,
                    symbols=parse_symbols(symbols),
                )
                fill_suggestions(result, found)
                return
            context.repository.migrate()
            report = run_adjust(
                context.action_sources(),
                repository=context.repository,
                config=context.config,
                calendar=context.calendar,
                clock=context.clock,
                reports_dir=context.reports_dir,
                symbols=parse_symbols(symbols),
                notes=load_notes(context.mismatch_notes_file),
            )
            fill_result(result, report)

    run_command("adjust", as_json=as_json, action=action)


def register(app: typer.Typer) -> None:
    app.command(
        help=bilingual(
            "Điều chỉnh giá theo sự kiện doanh nghiệp và so với CafeF.",
            "Adjust prices for corporate actions and compare them with CafeF.",
        )
    )(adjust)
