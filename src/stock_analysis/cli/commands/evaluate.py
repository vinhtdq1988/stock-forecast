"""`sa evaluate`: chấm các dự báo đã đáo hạn và lưu kết quả."""

from datetime import datetime
from typing import Annotated, Any

import typer

from stock_analysis.cli.commands.analyze import run_with_disclaimer
from stock_analysis.cli.composition import open_app
from stock_analysis.cli.help_text import bilingual
from stock_analysis.cli.output import (
    CommandResult,
    ConfigOption,
    ErrorItem,
    JsonOption,
    SymbolsOption,
    parse_symbols,
)
from stock_analysis.pipeline.evaluate import EvaluateResult, SymbolEvaluation, run_evaluate


def evaluation_summary(report: EvaluateResult) -> dict[str, int]:
    """Năm số của khóa `evaluation` trong khung JSON."""
    return {
        "scored": report.scored,
        "pending": report.pending,
        "unevaluable": report.unevaluable,
        "suspect": report.suspect,
        "superseded": report.superseded,
    }


def evaluation_line(report: EvaluateResult) -> str:
    """Một dòng tóm tắt cho người đọc."""
    return (
        f"Đã chấm {report.scored} dự báo, chờ dữ liệu {report.pending}, "
        f"không chấm được {report.unevaluable}, nghi vấn {report.suspect}, "
        f"thay thế {report.superseded}."
    )


def _item(item: SymbolEvaluation) -> dict[str, Any]:
    return {
        "symbol": item.symbol,
        "status": item.status,
        "scored": item.scored,
        "pending": len(item.pending),
        "unevaluable": item.unevaluable,
        "suspect": item.suspect,
        "superseded": item.superseded,
        "waiting": [
            {
                "forecast_id": p.forecast_id,
                "horizon": p.horizon,
                "as_of": p.as_of.isoformat(),
                "target_date": None if p.target_date is None else p.target_date.isoformat(),
                "reason": p.reason,
            }
            for p in item.pending
        ],
        "flagged": [
            {
                "horizon": f.horizon,
                "as_of": f.as_of.isoformat(),
                "target_date": None if f.target_date is None else f.target_date.isoformat(),
                "status": f.status,
                "reason": f.reason,
            }
            for f in item.flagged
        ],
    }


def fill_evaluation(result: CommandResult, report: EvaluateResult, extras: dict[str, Any]) -> None:
    """Đổi kết quả chấm điểm thành kết quả của lệnh.

    Chỉ mã lỗi mới là lỗi; chờ dữ liệu, không chấm được và nghi vấn chỉ là số liệu.
    """
    extras["evaluation"] = evaluation_summary(report)
    extras["data_day"] = report.data_day.isoformat()
    extras["report"] = None if report.report_path is None else str(report.report_path)
    result.warnings += report.warnings
    result.lines += [f"Ngày dữ liệu: {report.data_day}", evaluation_line(report)]
    for item in report.symbols:
        result.items.append(_item(item))
        result.lines.append(
            f"{item.symbol}: đã chấm {item.scored}, chờ dữ liệu {len(item.pending)}, "
            f"không chấm được {item.unevaluable}, nghi vấn {item.suspect}"
        )
        for row in item.flagged:
            reason = f": {row.reason}" if row.reason else ""
            result.lines.append(f"  {row.symbol} {row.horizon} {row.as_of} {row.status}{reason}")
        if item.error is not None:
            result.errors.append(
                ErrorItem(f"{item.symbol}: {item.error}", symbol=item.symbol, step="evaluate")
            )
    if report.report_path is not None:
        result.lines.append(f"Báo cáo: {report.report_path}")
    if report.failed:
        result.status = "failed" if len(report.failed) == len(report.symbols) else "partial"


def evaluate(
    symbols: SymbolsOption = "all",
    date_: Annotated[
        datetime | None,
        typer.Option(
            "--date",
            formats=["%Y-%m-%d"],
            help=bilingual(
                "Ngày dữ liệu để xét đáo hạn, mặc định ngày có giá mới nhất.",
                "Data day used to decide maturity, defaults to the latest day with prices.",
            ),
        ),
    ] = None,
    rescore: Annotated[
        bool,
        typer.Option(
            "--rescore",
            help=bilingual(
                "Chấm lại cả dự báo đã có kết quả; chỉ ghi dòng thay thế khi kết quả khác.",
                "Score again forecasts that already have results; writes a replacement row "
                "only when the result differs.",
            ),
        ),
    ] = False,
    config: ConfigOption = None,
    as_json: JsonOption = False,
) -> None:
    """Chấm các dự báo đã đáo hạn và lưu kết quả."""
    extras: dict[str, Any] = {}

    def action(result: CommandResult) -> None:
        with open_app(config) as context:
            context.repository.migrate()
            setup = context.analysis_setup()
            with context.run_lock().hold():
                report = run_evaluate(
                    setup,
                    repository=context.repository,
                    calendar=context.calendar,
                    clock=context.clock,
                    reports_dir=context.reports_dir,
                    data_day=None if date_ is None else date_.date(),
                    symbols=parse_symbols(symbols),
                    rescore=rescore,
                )
            fill_evaluation(result, report, extras)

    run_with_disclaimer("evaluate", as_json=as_json, action=action, extras=extras)


def register(app: typer.Typer) -> None:
    app.command(
        help=bilingual(
            "Chấm các dự báo đã đáo hạn và lưu kết quả.",
            "Score the matured forecasts and store the results.",
        )
    )(evaluate)
