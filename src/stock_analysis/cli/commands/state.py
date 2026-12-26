"""`sa state`: xem, duyệt, từ chối và khôi phục trạng thái học."""

import getpass
from collections.abc import Callable
from typing import Annotated

import typer

from stock_analysis.cli.composition import AppContext, open_app
from stock_analysis.cli.help_text import bilingual
from stock_analysis.cli.output import CommandResult, ConfigOption, JsonOption, run_command
from stock_analysis.core.learned import LearnedState, state_statuses
from stock_analysis.pipeline.learned_state import approve_state, reject_state, rollback_state

state_app = typer.Typer(
    help=bilingual(
        "Trạng thái học: xem, duyệt, khôi phục.", "Learned states: list, approve, roll back."
    ),
    no_args_is_help=True,
)

IdArgument = Annotated[
    str, typer.Argument(help=bilingual("Mã trạng thái học.", "Learned state id."))
]
NoteOption = Annotated[
    str, typer.Option("--note", help=bilingual("Lý do của quyết định.", "Reason of the decision."))
]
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

    run_command("state", as_json=as_json, action=wrapped)


def _decide(
    decision: Callable[..., LearnedState],
    done: str,
    state_id: str,
    *,
    note: str,
    by: str | None,
    config: ConfigOption,
    as_json: bool,
) -> None:
    def action(context: AppContext, result: CommandResult) -> None:
        actor = by or getpass.getuser()
        with context.run_lock().hold():
            state = decision(
                context.repository, state_id, actor=actor, note=note, now=context.clock.now()
            )
        result.items.append({"state_id": state.state_id, "actor": actor, "note": note})
        result.lines.append(f"{done} {state.state_id} (người quyết định: {actor})")

    _run(config, as_json, action)


def _model_lines(state: LearnedState) -> list[str]:
    """Chỉ số và khoảng ngày học của từng mô hình học máy trong một bản."""
    return [
        f"  {horizon} {name}: Brier {model.metrics.get('brier', float('nan')):.4f} "
        f"(đoán theo tần suất {model.metrics.get('brier_climatology', float('nan')):.4f}), "
        f"học từ {model.trained[0]} đến {model.trained[1]}, {model.n_train} mẫu"
        for horizon, params in state.params.items()
        for name, model in (("ml_trend", params.ml_trend), ("meta_model", params.meta_model))
        if model is not None
    ]


@state_app.command(
    "list",
    help=bilingual(
        "Liệt kê trạng thái học và lịch sử duyệt.", "List learned states and their history."
    ),
)
def list_(config: ConfigOption = None, as_json: JsonOption = False) -> None:
    """Liệt kê trạng thái học và lịch sử duyệt."""

    def action(context: AppContext, result: CommandResult) -> None:
        events = context.repository.load_state_events()
        statuses = state_statuses(events)
        for state in context.repository.load_learned_states():
            own = [event for event in events if event.state_id == state.state_id]
            status = statuses.get(state.state_id, "pending")
            result.items.append(
                {
                    **state.model_dump(mode="json"),
                    "status": status,
                    "events": [event.model_dump(mode="json") for event in own],
                }
            )
            result.lines.append(
                f"{state.state_id}  {status:<10} mốc {state.cutoff}  "
                f"model spec {state.model_spec_version}"
            )
            result.lines += _model_lines(state)
            result.lines += [
                f"  {event.at:%Y-%m-%d %H:%M} {event.kind} bởi {event.actor}"
                + (f": {event.note}" if event.note else "")
                for event in own
            ]
        if not result.items:
            result.lines.append("Chưa có trạng thái học nào.")

    _run(config, as_json, action)


@state_app.command("approve", help=bilingual("Duyệt một bản đang chờ.", "Approve a waiting state."))
def approve(
    state_id: IdArgument,
    note: NoteOption,
    by: ByOption = None,
    config: ConfigOption = None,
    as_json: JsonOption = False,
) -> None:
    """Duyệt một bản đang chờ; dự báo tạo sau đó dùng bản này."""
    _decide(approve_state, "Đã duyệt", state_id, note=note, by=by, config=config, as_json=as_json)


@state_app.command("reject", help=bilingual("Từ chối một bản đang chờ.", "Reject a waiting state."))
def reject(
    state_id: IdArgument,
    note: NoteOption,
    by: ByOption = None,
    config: ConfigOption = None,
    as_json: JsonOption = False,
) -> None:
    """Từ chối một bản đang chờ."""
    _decide(reject_state, "Đã từ chối", state_id, note=note, by=by, config=config, as_json=as_json)


@state_app.command(
    "rollback",
    help=bilingual(
        "Khôi phục một bản đã từng được duyệt; dự báo cũ không đổi.",
        "Restore a state approved before; old forecasts do not change.",
    ),
)
def rollback(
    to: Annotated[
        str,
        typer.Option(
            "--to", help=bilingual("Mã trạng thái cần khôi phục.", "Id of the state to restore.")
        ),
    ],
    note: NoteOption,
    by: ByOption = None,
    config: ConfigOption = None,
    as_json: JsonOption = False,
) -> None:
    """Khôi phục một bản đã từng được duyệt."""
    _decide(rollback_state, "Đã khôi phục", to, note=note, by=by, config=config, as_json=as_json)


def register(app: typer.Typer) -> None:
    app.add_typer(state_app, name="state")
