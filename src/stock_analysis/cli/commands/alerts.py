"""`sa alerts list|check|ack`: cảnh báo vận hành (FR-011)."""

from typing import Annotated

import typer

from stock_analysis.cli.commands.analyze import run_with_disclaimer
from stock_analysis.cli.composition import open_app
from stock_analysis.cli.help_text import bilingual
from stock_analysis.cli.output import CommandResult, ConfigOption, JsonOption
from stock_analysis.core.models import Alert

commands = typer.Typer(
    help=bilingual("Xem, kiểm tra và xác nhận cảnh báo.", "View, check and acknowledge alerts."),
    no_args_is_help=True,
)


def alert_line(alert: Alert) -> str:
    """Một dòng cho người đọc: số, loại, đối tượng, nội dung, số lần thấy."""
    state = "" if alert.status == "open" else f" — đã đóng ({alert.resolution})"
    return (
        f"#{alert.alert_id} [{alert.kind}] {alert.subject}: {alert.message} "
        f"(thấy {alert.occurrences} lần, từ {alert.first_seen_at:%Y-%m-%d %H:%M}){state}"
    )


def add_alerts(result: CommandResult, alerts: list[Alert]) -> None:
    """Thêm mỗi cảnh báo vào `items` (cho máy) và `lines` (cho người)."""
    for alert in alerts:
        result.items.append(alert.model_dump(mode="json"))
        result.lines.append(alert_line(alert))


@commands.command(
    "list",
    help=bilingual(
        "Các cảnh báo đang mở (mặc định) hoặc tất cả.", "Open alerts (default) or all alerts."
    ),
)
def list_(
    all_: Annotated[
        bool,
        typer.Option("--all", help=bilingual("Gồm cả cảnh báo đã đóng.", "Include closed alerts.")),
    ] = False,
    config: ConfigOption = None,
    as_json: JsonOption = False,
) -> None:
    """Các cảnh báo đang mở (mặc định) hoặc tất cả."""

    def action(result: CommandResult) -> None:
        with open_app(config) as context:
            context.repository.migrate()
            found = context.repository.list_alerts(include_resolved=all_)
        if not found:
            result.lines.append("Không có cảnh báo nào đang mở" if not all_ else "Chưa có cảnh báo")
        add_alerts(result, found)

    run_with_disclaimer("alerts_list", as_json=as_json, action=action)


@commands.command(
    help=bilingual(
        "Chạy bước `monitor` ngay, rồi in các cảnh báo đang mở.",
        "Run the `monitor` step now, then print the open alerts.",
    )
)
def check(config: ConfigOption = None, as_json: JsonOption = False) -> None:
    """Chạy bước `monitor` ngay, rồi in các cảnh báo đang mở."""

    def action(result: CommandResult) -> None:
        with open_app(config) as context:
            context.repository.migrate()
            outcome = context.monitor()
            opened = context.repository.list_alerts()
        result.lines.append(f"Đã kiểm tra: {outcome.summary}")
        add_alerts(result, opened)

    run_with_disclaimer("alerts_check", as_json=as_json, action=action)


@commands.command(
    help=bilingual(
        "Xác nhận đã xử lý một cảnh báo, để đóng nó.",
        "Acknowledge that an alert was handled, which closes it.",
    )
)
def ack(
    alert_id: Annotated[
        int,
        typer.Argument(
            help=bilingual(
                "Số của cảnh báo, xem bằng `sa alerts list`.",
                "Alert number, see `sa alerts list`.",
            )
        ),
    ],
    config: ConfigOption = None,
    as_json: JsonOption = False,
) -> None:
    """Xác nhận đã xử lý một cảnh báo, để đóng nó."""

    def action(result: CommandResult) -> None:
        with open_app(config) as context:
            context.repository.migrate()
            closed = context.repository.acknowledge(alert_id, at=context.clock.now())
        result.lines.append(f"Đã đóng cảnh báo số {alert_id}")
        add_alerts(result, [closed])

    run_with_disclaimer("alerts_ack", as_json=as_json, action=action)


def register(app: typer.Typer) -> None:
    app.add_typer(commands, name="alerts")
