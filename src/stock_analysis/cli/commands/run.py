"""`sa run daily` và `sa run auto`."""

from datetime import datetime
from typing import Annotated, Any

import typer

from stock_analysis.cli.commands.analyze import fill_result, run_with_disclaimer
from stock_analysis.cli.commands.evaluate import evaluation_line, evaluation_summary
from stock_analysis.cli.composition import open_app
from stock_analysis.cli.output import (
    CommandResult,
    ConfigOption,
    ErrorItem,
    JsonOption,
    SymbolsOption,
    parse_symbols,
)
from stock_analysis.core.errors import ConfigError
from stock_analysis.pipeline.auto import run_auto
from stock_analysis.pipeline.daily import DailyResult, run_daily
from stock_analysis.pipeline.ingest import latest_session

commands = typer.Typer(
    help="Chạy đủ các bước: nạp, kiểm tra, điều chỉnh, phân tích.", no_args_is_help=True
)


def _add_forecasts(
    result: CommandResult, outcome: DailyResult, extras: dict[str, Any] | None = None
) -> None:
    """Thêm dự báo và tóm tắt chấm điểm. Chấm điểm lỗi chỉ là cảnh báo, không đổi trạng thái."""
    if outcome.analysis is not None:
        fill_result(result, outcome.analysis, problems=False)
    if outcome.evaluation is not None:
        if extras is not None:
            extras["evaluation"] = evaluation_summary(outcome.evaluation)
        result.warnings += outcome.evaluation.warnings
        result.lines.append(evaluation_line(outcome.evaluation))
    if outcome.evaluation_error is not None:
        result.warnings.append(
            f"Chấm điểm không chạy được, dự báo mới vẫn đã lưu: {outcome.evaluation_error}. "
            "Chạy `sa evaluate` để chấm lại."
        )


def fill_daily(
    result: CommandResult, outcome: DailyResult, extras: dict[str, Any] | None = None
) -> None:
    """Kết quả của một phiên chạy tay: mã chưa xong và nguồn chưa có file đều là lỗi."""
    _add_forecasts(result, outcome, extras)
    result.status = "failed" if outcome.status == "waiting" else outcome.status
    day = outcome.session.isoformat()
    for symbol, reason in outcome.missing.items():
        message = f"{symbol}: {reason}"
        result.errors.append(ErrorItem(message, symbol=symbol, date=day, step="daily"))
    if not outcome.missing and result.status == "failed":
        result.errors.append(ErrorItem(outcome.message, date=day, step="daily"))


@commands.command()
def daily(
    date_: Annotated[
        datetime | None,
        typer.Option("--date", formats=["%Y-%m-%d"], help="Phiên cần chạy, mặc định gần nhất."),
    ] = None,
    symbols: SymbolsOption = "all",
    config: ConfigOption = None,
    as_json: JsonOption = False,
) -> None:
    """Chạy đủ các bước cho một phiên."""
    extras: dict[str, Any] = {}

    def action(result: CommandResult) -> None:
        with open_app(config) as context:
            calendar = context.calendar
            session = (
                latest_session(context.clock, calendar, context.config)
                if date_ is None
                else date_.date()
            )
            if not calendar.is_trading_day(session):
                raise ConfigError(f"Ngày {session} không phải ngày giao dịch")
            context.repository.migrate()
            setup = context.analysis_setup()
            with context.run_lock().hold():
                outcome = run_daily(
                    setup,
                    source=context.data_source(),
                    repository=context.repository,
                    sources=context.action_sources(),
                    calendar=calendar,
                    clock=context.clock,
                    reports_dir=context.reports_dir,
                    session=session,
                    symbols=parse_symbols(symbols),
                )
            fill_daily(result, outcome, extras)
            result.lines.append(f"Phiên {session}: {outcome.status}")

    run_with_disclaimer("run_daily", as_json=as_json, action=action, extras=extras)


@commands.command()
def auto(config: ConfigOption = None, as_json: JsonOption = False) -> None:
    """Tự xét có việc cần làm không rồi chạy. Dành cho bộ lập lịch."""
    extras: dict[str, Any] = {}

    def action(result: CommandResult) -> None:
        with open_app(config) as context:
            context.repository.migrate()
            outcome = run_auto(
                context.analysis_setup(),
                source=context.data_source(),
                repository=context.repository,
                sources=context.action_sources(),
                calendar=context.calendar,
                clock=context.clock,
                lock=context.run_lock(),
                reports_dir=context.reports_dir,
            )
            result.items.append(
                {
                    "action": outcome.action,
                    "session": outcome.session.isoformat(),
                    "symbols": list(outcome.symbols),
                    "reason": outcome.reason,
                }
            )
            if outcome.daily is not None:
                _add_forecasts(result, outcome.daily, extras)
            result.status = outcome.status
            result.lines.append(outcome.reason)
            if outcome.status != "ok":
                result.errors.append(
                    ErrorItem(outcome.reason, date=outcome.session.isoformat(), step="daily")
                )

    run_with_disclaimer("run_auto", as_json=as_json, action=action, extras=extras)


def register(app: typer.Typer) -> None:
    app.add_typer(commands, name="run")
