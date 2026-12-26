"""`sa challenger`: bật, xem và đóng mô hình chạy shadow (spec 003, US1)."""

import getpass
from collections.abc import Callable
from pathlib import Path
from typing import Annotated

import typer

from stock_analysis.cli.composition import AppContext, open_app
from stock_analysis.cli.help_text import bilingual
from stock_analysis.cli.output import CommandResult, ConfigOption, JsonOption, run_command
from stock_analysis.config.overlay import read_overlay
from stock_analysis.pipeline.challengers import add_challenger, close_challenger

challenger_app = typer.Typer(
    help=bilingual(
        "Mô hình ứng viên chạy shadow: bật, xem, đóng.",
        "Candidate models running in shadow: add, list, close.",
    ),
    no_args_is_help=True,
)

ByOption = Annotated[
    str | None,
    typer.Option(
        "--by",
        help=bilingual(
            "Người quyết định, mặc định là tên người dùng của máy.",
            "Who decides, defaults to the user name of this computer.",
        ),
    ),
]


def _run(
    config: ConfigOption, as_json: bool, action: Callable[[AppContext, CommandResult], None]
) -> None:
    def wrapped(result: CommandResult) -> None:
        with open_app(config) as context:
            context.repository.migrate()
            action(context, result)

    run_command("challenger", as_json=as_json, action=wrapped)


@challenger_app.command(
    "add",
    help=bilingual(
        "Bật một challenger. Nội dung file phủ được lưu lại nên sửa file sau đó không có tác dụng.",
        "Add a challenger. The overlay is stored, so later edits of the file have no effect.",
    ),
)
def add(
    experiment: Annotated[
        str,
        typer.Option(
            "--experiment",
            help=bilingual(
                "Thí nghiệm đã đăng ký với đúng file phủ này.",
                "Experiment registered with this same overlay.",
            ),
        ),
    ],
    overlay: Annotated[
        Path,
        typer.Option(
            "--overlay", help=bilingual("File phủ của mô hình.", "Overlay file of the model.")
        ),
    ],
    by: ByOption = None,
    config: ConfigOption = None,
    as_json: JsonOption = False,
) -> None:
    """Bật một challenger chạy shadow."""

    def action(context: AppContext, result: CommandResult) -> None:
        content = read_overlay(overlay)
        spec = context.with_overlay(content).model_spec_version
        with context.run_lock().hold():
            found = add_challenger(
                context.repository,
                experiment_id=experiment,
                overlay=content,
                spec=spec,
                champion_spec=context.champion_version(),
                limit=context.config.champion_challenger.max_challengers,
                actor=by or getpass.getuser(),
                now=context.clock.now(),
            )
        result.items.append(found.model_dump(mode="json"))
        result.lines.append(f"Đã bật challenger {spec} (thí nghiệm {experiment})")

    _run(config, as_json, action)


@challenger_app.command(
    "list", help=bilingual("Liệt kê challenger và trạng thái.", "List challengers and their state.")
)
def list_(config: ConfigOption = None, as_json: JsonOption = False) -> None:
    """Liệt kê challenger, trạng thái và lịch sử mở đóng."""

    def action(context: AppContext, result: CommandResult) -> None:
        events = context.repository.load_challenger_events()
        for item in context.repository.load_challengers():
            own = [event for event in events if event.key == item.key]
            status = own[-1].kind
            result.items.append(
                {
                    **item.model_dump(mode="json"),
                    "status": status,
                    "events": [event.model_dump(mode="json") for event in own],
                }
            )
            result.lines.append(
                f"{item.model_spec_version}  {status:<9} thí nghiệm {item.experiment_id}"
            )
            result.lines += [
                f"  {event.at:%Y-%m-%d %H:%M} {event.kind} bởi {event.actor}"
                + (f": {event.note}" if event.note else "")
                for event in own
            ]
        if not result.items:
            result.lines.append("Chưa có challenger nào.")

    _run(config, as_json, action)


@challenger_app.command(
    "close",
    help=bilingual(
        "Đóng một challenger; dự báo đã lưu giữ nguyên.",
        "Close a challenger; its stored forecasts are kept.",
    ),
)
def close(
    spec: Annotated[
        str,
        typer.Argument(
            help=bilingual("Mã mô hình của challenger.", "Model spec of the challenger.")
        ),
    ],
    note: Annotated[
        str, typer.Option("--note", help=bilingual("Lý do đóng.", "Why it is closed."))
    ] = "",
    by: ByOption = None,
    config: ConfigOption = None,
    as_json: JsonOption = False,
) -> None:
    """Đóng một challenger đang chạy."""

    def action(context: AppContext, result: CommandResult) -> None:
        with context.run_lock().hold():
            found = close_challenger(
                context.repository,
                spec,
                actor=by or getpass.getuser(),
                note=note,
                now=context.clock.now(),
            )
        result.items.append(found.model_dump(mode="json"))
        result.lines.append(f"Đã đóng challenger {spec}")

    _run(config, as_json, action)


def register(app: typer.Typer) -> None:
    app.add_typer(challenger_app, name="challenger")
