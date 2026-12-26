"""`sa rerun`: chạy lại hoặc chạy bù một khoảng ngày (không thông báo, không là dự báo thật)."""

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
from stock_analysis.pipeline.rerun import RerunDay, run_rerun
from stock_analysis.pipeline.steps import STEP_ORDER, parse_steps


def _item(day: RerunDay) -> dict[str, Any]:
    forecasts = (
        [] if day.daily is None or day.daily.analysis is None else day.daily.analysis.symbols
    )
    return {
        "session": day.session.isoformat(),
        "run_id": day.run_id,
        "status": day.status,
        "forecasts": sum(len(item.forecasts) for item in forecasts),
        "reason": day.reason,
        "post_steps": [
            {"name": step.name, "status": step.status}
            for step in (day.daily.post_steps if day.daily else [])
        ],
    }


def rerun(
    from_: Annotated[
        datetime,
        typer.Option(
            "--from",
            formats=["%Y-%m-%d"],
            help=bilingual("Ngày đầu của khoảng chạy lại.", "First day of the range to rerun."),
        ),
    ],
    to: Annotated[
        datetime,
        typer.Option(
            "--to",
            formats=["%Y-%m-%d"],
            help=bilingual(
                "Ngày cuối, không sau phiên gần nhất.",
                "Last day, not after the latest session.",
            ),
        ),
    ],
    steps: Annotated[
        str,
        typer.Option(
            "--steps",
            help=bilingual(
                f"Các bước cần chạy, cách nhau bằng dấu phẩy: {STEP_ORDER}.",
                f"Comma-separated steps to run: {STEP_ORDER}.",
            ),
        ),
    ] = ",".join(STEP_ORDER),
    symbols: SymbolsOption = "all",
    config: ConfigOption = None,
    as_json: JsonOption = False,
) -> None:
    """Chạy lại các phiên trong khoảng ngày (chạy bù). Dự báo bù không phải dự báo thật."""

    def action(result: CommandResult) -> None:
        chosen = parse_steps(steps)
        with open_app(config) as context:
            context.repository.migrate()
            with context.run_lock().hold():
                outcome = run_rerun(
                    context.champion_setups(),
                    config=context.config,
                    source=context.data_source(),
                    fallbacks=context.fallback_sources(),
                    repository=context.repository,
                    sources=context.action_sources(),
                    calendar=context.calendar,
                    clock=context.clock,
                    reports_dir=context.reports_dir,
                    start=from_.date(),
                    end=to.date(),
                    steps=chosen,
                    symbols=parse_symbols(symbols),
                    post_steps=context.post_steps(),
                )
        result.status = outcome.status
        for day in outcome.days:
            result.items.append(_item(day))
            result.lines.append(f"Phiên {day.session}: {day.status}")
            if day.status != "ok":
                message = f"Phiên {day.session}: {day.reason or day.status}"
                result.errors.append(ErrorItem(message, date=day.session.isoformat(), step="rerun"))
            for step in day.daily.post_steps if day.daily else ():
                if step.status == "failed":
                    result.warnings.append(
                        f"Phiên {day.session}: bước phụ {step.name} lỗi: {step.message}"
                    )

    run_with_disclaimer("rerun", as_json=as_json, action=action)


def register(app: typer.Typer) -> None:
    app.command(
        help=bilingual(
            "Chạy lại các phiên trong khoảng ngày (chạy bù). Dự báo bù không phải dự báo thật.",
            "Rerun the sessions in a date range (backfill). Backfilled forecasts are not "
            "live forecasts.",
        )
    )(rerun)
