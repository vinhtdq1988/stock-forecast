"""`sa ingest`: nạp giá từ file nạp tay, hoặc tải phiên gần nhất."""

from dataclasses import asdict
from datetime import datetime
from enum import StrEnum
from pathlib import Path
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
from stock_analysis.pipeline.ingest import IngestReport, run_ingest


class Mode(StrEnum):
    """Chế độ nạp (F1.03).

    `backfill` nạp theo khoảng ngày người dùng chỉ định; `incremental` nạp từ phiên đã lưu mới nhất.
    """

    BACKFILL = "backfill"
    INCREMENTAL = "incremental"


def fill_result(result: CommandResult, report: IngestReport, step: str) -> None:
    """Đổi báo cáo nạp dữ liệu thành kết quả của lệnh."""
    if report.status == "waiting":
        result.lines.append(f"Đang chờ nguồn: {report.message}")
        return
    if report.status == "failed" and report.source_status is not None:
        result.status = "failed"
        day = None if report.session is None else report.session.isoformat()
        result.errors.append(ErrorItem(str(report.message), date=day, step=step))
        return

    result.status = "ok" if report.status == "ok" else report.status
    if report.message:
        result.lines.append(report.message)
    if report.source_id:
        result.lines.append(f"Nguồn đã dùng: {report.source_id}")
    result.lines += [f"Phần thiếu: {note}" for note in report.notes]
    for item in report.items:
        data = asdict(item)
        del data["errors"]
        result.items.append(data)
        result.errors += [
            ErrorItem(f"{item.symbol}: {error}", symbol=item.symbol, step=step)
            for error in item.errors
        ]
        result.lines.append(
            f"{item.symbol:<8} mới {item.inserted:>6}  sửa {item.updated:>4}  "
            f"giữ nguyên {item.unchanged:>6}  {item.first_date or '-'} → {item.last_date or '-'}"
        )
        if item.files:
            result.lines.append(f"         nguồn: {', '.join(item.files)}")
        result.lines += [f"         cảnh báo: {warning}" for warning in item.warnings]


def ingest(
    file: Annotated[
        list[Path] | None,
        typer.Option(
            "--file",
            help=bilingual(
                "File zip của CafeF để nạp tay; lặp lại được.",
                "CafeF zip file to load by hand; can be repeated.",
            ),
        ),
    ] = None,
    mode: Annotated[
        Mode,
        typer.Option(
            help=bilingual(
                "File CafeF chứa toàn bộ lịch sử nên hai chế độ so như nhau.",
                "A CafeF file holds the whole history, so both modes behave the same.",
            )
        ),
    ] = Mode.INCREMENTAL,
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
    symbols: SymbolsOption = "all",
    source_id: Annotated[
        str | None,
        typer.Option(
            "--source",
            help=bilingual(
                "Chỉ dùng nguồn này (theo id), không chuyển sang nguồn dự phòng.",
                "Use only this source (by id) and never fall back to another.",
            ),
        ),
    ] = None,
    dry_run: Annotated[
        bool,
        typer.Option(
            "--dry-run",
            help=bilingual("Chỉ cho biết sẽ thay đổi gì.", "Only show what would change."),
        ),
    ] = False,
    config: ConfigOption = None,
    as_json: JsonOption = False,
) -> None:
    """Nạp giá vào cơ sở dữ liệu."""

    def action(result: CommandResult) -> None:
        with open_app(config) as context:
            context.repository.migrate()
            report = run_ingest(
                source=context.data_source(source_id),
                fallbacks=[] if source_id else context.fallback_sources(),
                repository=context.repository,
                config=context.config,
                clock=context.clock,
                calendar=context.calendar,
                paths=file,
                symbols=parse_symbols(symbols),
                date_from=None if date_from is None else date_from.date(),
                date_to=None if date_to is None else date_to.date(),
                dry_run=dry_run,
            )
            fill_result(result, report, "ingest")

    run_command("ingest", as_json=as_json, action=action)


def register(app: typer.Typer) -> None:
    app.command(help=bilingual("Nạp giá vào cơ sở dữ liệu.", "Load prices into the database."))(
        ingest
    )
