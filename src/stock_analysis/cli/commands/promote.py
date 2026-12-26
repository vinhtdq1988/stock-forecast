"""`sa promote`: đưa một challenger lên làm champion (spec 003, US1)."""

import getpass
from contextlib import nullcontext
from typing import Annotated

import typer

from stock_analysis.cli.composition import AppContext, open_app
from stock_analysis.cli.help_text import bilingual
from stock_analysis.cli.output import (
    CommandResult,
    ConfigOption,
    ErrorItem,
    JsonOption,
    run_command,
)
from stock_analysis.pipeline.challengers import require_open
from stock_analysis.pipeline.ingest import latest_session
from stock_analysis.pipeline.promotion import Assessment, assess, effective_session, promote


def _assess(context: AppContext, spec: str, *, confirm: bool, note: str) -> Assessment:
    overlay = require_open(context.repository, spec).overlay
    return assess(
        context.repository,
        spec,
        champion_spec=context.champion_version(),
        computed_spec=context.with_overlay(overlay).model_spec_version,
        config=context.config,
        session=latest_session(context.clock, context.calendar, context.config),
        confirm=confirm,
        note=note,
    )


def _describe(result: CommandResult, found: Assessment) -> None:
    result.lines.append(
        f"Challenger {found.challenger.model_spec_version} "
        f"(thí nghiệm {found.experiment.experiment_id}) so với champion {found.champion_spec}"
    )
    result.lines += [
        f"[{'đạt' if item.passed else 'KHÔNG ĐẠT'}] {item.name}: {item.detail}"
        for item in found.conditions
    ]
    result.lines += [f"[TỪ CHỐI] {reason}" for reason in found.blockers]


def promote_command(
    spec: Annotated[
        str,
        typer.Option(
            "--spec",
            help=bilingual(
                "Mã mô hình của challenger đang chạy.", "Model spec of a running challenger."
            ),
        ),
    ],
    dry_run: Annotated[
        bool,
        typer.Option(
            "--dry-run",
            help=bilingual(
                "Chỉ in kết quả từng điều kiện, không ghi gì.",
                "Only print the result of each condition, write nothing.",
            ),
        ),
    ] = False,
    confirm: Annotated[
        bool,
        typer.Option(
            "--confirm",
            help=bilingual("Xác nhận đổi champion.", "Confirm the change of champion."),
        ),
    ] = False,
    note: Annotated[
        str, typer.Option("--note", help=bilingual("Lý do duyệt.", "Why it is approved."))
    ] = "",
    by: Annotated[
        str | None,
        typer.Option(
            "--by",
            help=bilingual(
                "Người duyệt, mặc định là tên người dùng của máy.",
                "Approver, defaults to the user name of this computer.",
            ),
        ),
    ] = None,
    config: ConfigOption = None,
    as_json: JsonOption = False,
) -> None:
    """Kiểm bốn điều kiện rồi đổi champion từ phiên kế tiếp."""

    def action(result: CommandResult) -> None:
        with open_app(config) as context:
            context.repository.migrate()
            # Xét và ghi trong cùng một lần giữ khóa, để bằng chứng không đổi ở giữa.
            with nullcontext() if dry_run else context.run_lock().hold():
                found = _assess(context, spec, confirm=confirm, note=note)
                effective = effective_session(
                    context.repository,
                    clock=context.clock,
                    calendar=context.calendar,
                    config=context.config,
                )
                _describe(result, found)
                result.items.append(
                    {
                        "model_spec_version": spec,
                        "champion_spec": found.champion_spec,
                        "experiment_id": found.experiment.experiment_id,
                        "passed": found.passed,
                        "conditions": [item.model_dump(mode="json") for item in found.conditions],
                        "blockers": list(found.blockers),
                        "effective_from": effective.isoformat() if found.passed else None,
                        "dry_run": dry_run,
                    }
                )
                if dry_run:
                    result.lines.append("Chạy thử, không ghi gì.")
                    return
                if not found.passed:
                    result.status = "failed"
                    result.errors.append(
                        ErrorItem("Chưa đủ điều kiện, champion giữ nguyên", step="promote")
                    )
                    return
                promote(
                    context.repository,
                    found,
                    approver=by or getpass.getuser(),
                    note=note,
                    now=context.clock.now(),
                    effective_from=effective,
                )
                result.lines.append(f"Đã promotion. {spec} là champion từ phiên {effective}")

    run_command("promote", as_json=as_json, action=action)


def register(app: typer.Typer) -> None:
    app.command(
        "promote",
        help=bilingual(
            "Đưa một challenger lên làm champion sau khi đủ bốn điều kiện.",
            "Make a challenger the champion once all four conditions hold.",
        ),
    )(promote_command)
