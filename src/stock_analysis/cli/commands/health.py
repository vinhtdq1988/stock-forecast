"""`sa health`: lần chạy gần nhất, dữ liệu mới nhất, phiên bị lỡ hoặc thất bại."""

from collections.abc import Sequence
from datetime import datetime
from typing import Annotated

import typer

from stock_analysis.cli.commands.alerts import alert_line
from stock_analysis.cli.composition import open_app
from stock_analysis.cli.help_text import bilingual
from stock_analysis.cli.output import (
    CommandResult,
    ConfigOption,
    ErrorItem,
    JsonOption,
    run_command,
)
from stock_analysis.core.models import Alert
from stock_analysis.pipeline.health import HealthReport, SessionHealth, collect_health
from stock_analysis.pipeline.success_rate import SuccessRate

_STATUS_TEXT = {
    "waiting": "đang chờ",
    "complete": "đủ dự báo thật",
    "partial": "thiếu một phần",
    "failed": "thất bại",
}


def _label(item: SessionHealth) -> str:
    return "bị lỡ" if item.missed else _STATUS_TEXT[item.status]


def _success_line(found: SuccessRate) -> str:
    if found.rate is None:
        return "Tỷ lệ chạy thành công: chưa có phiên nào để tính"
    return (
        f"Tỷ lệ chạy thành công: {found.first_try + found.after_retry}/{found.total} phiên "
        f"({found.rate:.1%}); ngay lần đầu {found.first_try}, sau khi thử lại "
        f"{found.after_retry}, thất bại hoặc bị lỡ {found.failed}"
    )


def fill_health(result: CommandResult, report: HealthReport, alerts: Sequence[Alert] = ()) -> None:
    last = report.last_run
    result.items.append(
        {
            "kind": "summary",
            "last_run": None
            if last is None
            else {
                "step": last.step,
                "symbol": last.symbol,
                "status": last.status,
                "started_at": last.started_at.isoformat(),
                "message": last.message,
            },
            "latest_data": None if report.latest_data is None else report.latest_data.isoformat(),
            "raw_bytes": report.raw_bytes,
            "since": None if report.start is None else report.start.isoformat(),
            "success": {
                "sessions": report.success.total,
                "first_try": report.success.first_try,
                "after_retry": report.success.after_retry,
                "failed": report.success.failed,
                "rate": report.success.rate,
            },
            "alerts": [alert.model_dump(mode="json") for alert in alerts],
        }
    )
    result.lines.append(
        "Lần chạy gần nhất: chưa có"
        if last is None
        else f"Lần chạy gần nhất: {last.step} ({last.status}) lúc {last.started_at:%Y-%m-%d %H:%M}"
    )
    result.lines.append(f"Dữ liệu mới nhất: {report.latest_data or 'chưa có'}")
    result.lines.append(f"Kho thô: {report.raw_bytes / 1_000_000:.1f} MB")
    result.lines.append(_success_line(report.success))
    result.lines.append(f"Cảnh báo đang mở: {len(alerts)}")
    result.lines += [f"  {alert_line(alert)}" for alert in alerts]
    if report.start is None:
        result.lines.append("Chưa cài lịch (`sa schedule install`), nên chưa đếm phiên bị lỡ")

    for item in report.sessions:
        day = item.session.isoformat()
        result.items.append(
            {
                "kind": "session",
                "session": day,
                "status": item.status,
                "missed": item.missed,
                "model_spec_version": item.model_spec_version,
                "missing": item.missing,
            }
        )
        result.lines.append(f"{day}  {_label(item)}")
        result.lines += [f"  {symbol}: {reason}" for symbol, reason in item.missing.items()]
    for item in report.problems:
        reasons = "; ".join(f"{symbol}: {reason}" for symbol, reason in item.missing.items())
        message = f"Phiên {item.session} {_label(item)}: {reasons}"
        result.errors.append(ErrorItem(message, date=item.session.isoformat(), step="health"))
    if report.problems:
        result.status = "partial"


def health(
    since: Annotated[
        datetime | None,
        typer.Option(
            "--since",
            formats=["%Y-%m-%d"],
            help=bilingual("Xét các phiên từ ngày này.", "Check sessions from this date on."),
        ),
    ] = None,
    config: ConfigOption = None,
    as_json: JsonOption = False,
) -> None:
    """Xem tình trạng chạy tự động và các phiên bị lỡ."""

    def action(result: CommandResult) -> None:
        with open_app(config) as context:
            context.repository.migrate()
            report = collect_health(
                repository=context.repository,
                config=context.config,
                calendar=context.calendar,
                clock=context.clock,
                current_version=context.champion_version(),
                since=None if since is None else since.date(),
            )
            fill_health(result, report, context.repository.list_alerts())

    run_command("health", as_json=as_json, action=action)


def register(app: typer.Typer) -> None:
    app.command(
        help=bilingual(
            "Xem tình trạng chạy tự động và các phiên bị lỡ.",
            "Show the state of the automatic runs and any missed sessions.",
        )
    )(health)
