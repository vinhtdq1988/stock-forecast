"""`sa refit`: tái học trọng số và bộ hiệu chỉnh ngay, không chờ đến mốc."""

from typing import Annotated

import typer

from stock_analysis.cli.composition import open_app
from stock_analysis.cli.help_text import bilingual
from stock_analysis.cli.output import CommandResult, ConfigOption, JsonOption, run_command
from stock_analysis.pipeline.learn import LearnResult


def _fill(result: CommandResult, found: LearnResult, *, dry_run: bool) -> None:
    refit = found.result
    state = refit.state if refit else None
    result.items.append(
        {
            "outcome": found.outcome,
            "cutoff": found.cutoff.isoformat() if found.cutoff else None,
            "state_id": state.state_id if state else None,
            "dry_run": dry_run,
            "message": found.message,
            "params": {
                name: params.model_dump(mode="json")
                for name, params in (state.params if state else {}).items()
            },
            "guards": [guard.model_dump(mode="json") for guard in (refit.guards if refit else ())],
        }
    )
    result.lines.append(found.message)
    for guard in refit.guards if refit else ():
        value = "" if guard.value is None else f" {guard.value:.4f}"
        limit = "" if guard.limit is None else f" (giới hạn {guard.limit:.4f})"
        detail = f"; {guard.detail}" if guard.detail else ""
        result.lines.append(f"  {guard.horizon} {guard.name}: {guard.status}{value}{limit}{detail}")
    for name, params in (state.params if state else {}).items():
        weights = ", ".join(f"{key} {value:.3f}" for key, value in params.weights.items())
        result.lines.append(f"  {name} trọng số: {weights}")
        result.lines += [f"    {note}" for note in params.notes]
    if dry_run:
        result.lines.append("Chạy thử: không lưu trạng thái, sự kiện hay cảnh báo nào.")


def refit(
    dry_run: Annotated[
        bool,
        typer.Option(
            "--dry-run",
            help=bilingual(
                "Chỉ in kết quả; không lưu trạng thái, sự kiện hay cảnh báo.",
                "Only print the result; do not store any state, event or alert.",
            ),
        ),
    ] = False,
    spec: Annotated[
        str | None,
        typer.Option(
            "--spec",
            help=bilingual(
                "Mã mô hình của challenger đang chạy; bỏ trống thì tái học champion.",
                "Model spec of a running challenger; leave out to refit the champion.",
            ),
        ),
    ] = None,
    config: ConfigOption = None,
    as_json: JsonOption = False,
) -> None:
    """Tái học ngay tại mốc gần nhất."""

    def action(result: CommandResult) -> None:
        with open_app(config) as context:
            context.repository.migrate()
            with context.run_lock().hold():
                found = context.learn(spec=spec, force=True, dry_run=dry_run)
            _fill(result, found, dry_run=dry_run)

    run_command("refit", as_json=as_json, action=action)


def register(app: typer.Typer) -> None:
    app.command(
        help=bilingual(
            "Tái học ngay; ứng viên đạt rào chắn sẽ chờ duyệt.",
            "Refit now; a candidate that passes the guards waits for approval.",
        )
    )(refit)
