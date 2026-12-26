"""`sa monitor`: xem số đo drift, đặt ngưỡng và thoát safe mode."""

import getpass
from typing import Annotated, Any

import typer

from stock_analysis.cli.composition import AppContext, open_app
from stock_analysis.cli.help_text import bilingual
from stock_analysis.cli.output import CommandResult, ConfigOption, JsonOption, run_command
from stock_analysis.pipeline.degradation import latest_measures
from stock_analysis.pipeline.drift import drift_streaks
from stock_analysis.pipeline.safe_mode import in_safe_mode, resume

monitor_app = typer.Typer(
    help=bilingual(
        "Drift và safe mode: xem, đặt ngưỡng, thoát.", "Drift and safe mode: show, calibrate, exit."
    ),
    no_args_is_help=True,
)


_NO_SEQUENTIAL = (
    "Chưa có ngưỡng cảnh báo suy giảm: cần một lần `sa backtest` của mô hình hiện hành, rồi chạy "
    "`sa monitor calibrate`."
)


def _number(value: float | None) -> str:
    return "—" if value is None else f"{value:.4f}"


def _status(context: AppContext, result: CommandResult) -> None:
    repository = context.repository
    events = repository.load_monitor_events("measure")
    reference = repository.latest_drift_reference(context.champion_version())
    entered = in_safe_mode(repository.load_safe_mode_events())
    streaks = drift_streaks(events)
    session = max((event.session for event in events), default=None)
    latest = {event.key: event.payload for event in events if event.session == session}
    measures: list[dict[str, Any]] = [
        {"name": name, **payload, "streak": streaks[name].count if name in streaks else 0}
        for name, payload in sorted(latest.items())
    ]
    sequential = [
        {"horizon": horizon, "session": event.session.isoformat(), **event.payload}
        for horizon, event in latest_measures(
            repository.load_monitor_events("sequential"), context.champion_version()
        ).items()
    ]
    result.items.append(
        {
            "session": session.isoformat() if session else None,
            "calibrated_at": reference.created_at.isoformat() if reference else None,
            "safe_mode": entered.model_dump(mode="json") if entered else None,
            "measures": measures,
            "sequential": sequential,
        }
    )
    if entered is None:
        result.lines.append("Safe mode: tắt")
    else:
        result.lines.append(f"Safe mode: BẬT từ phiên {entered.effective_from}: {entered.reason}")
        result.lines.append("  Thoát bằng: sa monitor resume --reason <lý do>")
    if reference is None:
        result.lines.append(
            "Chưa đặt ngưỡng cho mô hình hiện hành; chạy `sa monitor calibrate` để có cảnh báo."
        )
    elif not reference.payload.get("sequential"):
        result.lines.append(_NO_SEQUENTIAL)
    for row in sequential:
        result.lines.append(
            f"Suy giảm {row['horizon']}: {_number(row['value'])} (ngưỡng {_number(row['limit'])}), "
            f"so với {row['baseline']}, {row['sessions']} phiên có kết quả"
        )
    if session is None:
        result.lines.append("Chưa có số đo nào.")
        return
    result.lines.append(f"Số đo của phiên {session}:")
    for row in measures:
        mark = f"  vượt {row['streak']} phiên liên tiếp" if row["streak"] else ""
        result.lines.append(
            f"  {row['name']:<36} {_number(row['value'])} (ngưỡng {_number(row['limit'])}){mark}"
        )


@monitor_app.command(
    "status",
    help=bilingual(
        "Xem số đo drift, ngưỡng và safe mode.", "Show drift measures, limits and safe mode."
    ),
)
def status(config: ConfigOption = None, as_json: JsonOption = False) -> None:
    """Xem số đo drift của phiên gần nhất, ngưỡng và safe mode."""

    def action(result: CommandResult) -> None:
        with open_app(config) as context:
            context.repository.migrate()
            _status(context, result)

    run_command("monitor", as_json=as_json, action=action)


@monitor_app.command(
    "calibrate",
    help=bilingual(
        "Đặt ngưỡng drift từ dữ liệu phát triển; bản cũ được giữ.",
        "Set drift limits from development data; older limits are kept.",
    ),
)
def calibrate(config: ConfigOption = None, as_json: JsonOption = False) -> None:
    """Đặt ngưỡng drift từ dữ liệu phát triển."""

    def action(result: CommandResult) -> None:
        with open_app(config) as context:
            context.repository.migrate()
            with context.run_lock().hold():
                reference = context.calibrate_drift()
        if reference is None:
            result.status = "partial"
            result.lines.append("Chưa đủ dữ liệu phát triển để đặt ngưỡng; không lưu gì.")
            return
        result.items.append(reference.model_dump(mode="json"))
        result.lines.append(
            f"Đã đặt ngưỡng từ dữ liệu {reference.date_from} đến {reference.date_to}:"
        )
        result.lines += [
            f"  {name:<36} ngưỡng {item['limit']:.4f}"
            for name, item in reference.payload["metrics"].items()
        ]
        sequential = reference.payload.get("sequential")
        if not sequential:
            result.lines.append(_NO_SEQUENTIAL)
            return
        result.lines += [
            f"Ngưỡng suy giảm {name}: {item['reference']['limit']:.4f}, so với {item['baseline']}, "
            f"từ backtest {item['date_from']} đến {item['date_to']}"
            for name, item in sequential["horizons"].items()
        ]

    run_command("monitor", as_json=as_json, action=action)


@monitor_app.command(
    "resume",
    help=bilingual("Thoát safe mode sau khi đã xem xét.", "Leave safe mode after a review."),
)
def resume_(
    reason: Annotated[
        str, typer.Option("--reason", help=bilingual("Lý do thoát.", "Why it is safe to leave."))
    ],
    by: Annotated[
        str | None,
        typer.Option(
            "--by",
            help=bilingual(
                "Người quyết định, mặc định là tên người dùng của máy.",
                "Who decides, defaults to the user name of this computer.",
            ),
        ),
    ] = None,
    config: ConfigOption = None,
    as_json: JsonOption = False,
) -> None:
    """Thoát safe mode; dự báo sau đó dùng lại trạng thái đang duyệt."""

    def action(result: CommandResult) -> None:
        actor = by or getpass.getuser()
        with open_app(config) as context:
            context.repository.migrate()
            with context.run_lock().hold():
                resume(context.repository, actor=actor, reason=reason, now=context.clock.now())
        result.items.append({"actor": actor, "reason": reason})
        result.lines.append(f"Đã thoát safe mode (người quyết định: {actor})")

    run_command("monitor", as_json=as_json, action=action)


def register(app: typer.Typer) -> None:
    app.add_typer(monitor_app, name="monitor")
