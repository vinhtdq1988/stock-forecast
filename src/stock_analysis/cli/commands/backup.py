"""`sa backup run|list|restore|verify`: sao lưu và khôi phục dữ liệu (FR-010)."""

from pathlib import Path
from typing import Annotated

import typer

from stock_analysis.cli.commands.analyze import run_with_disclaimer
from stock_analysis.cli.composition import open_app
from stock_analysis.cli.help_text import bilingual
from stock_analysis.cli.output import CommandResult, ConfigOption, JsonOption
from stock_analysis.pipeline.backup import run_restore

commands = typer.Typer(
    help=bilingual(
        "Sao lưu, khôi phục và kiểm tra kho sao lưu.",
        "Back up, restore and verify the backup repository.",
    ),
    no_args_is_help=True,
)


@commands.command(
    help=bilingual(
        "Sao lưu ngay: cơ sở dữ liệu, cấu hình, dữ liệu thô và kết quả. Chạy được cả khi tắt "
        "sao lưu tự động (`backup.enabled: false`).",
        "Back up now: database, configuration, raw data and results. Works even when "
        "automatic backup is off (`backup.enabled: false`).",
    )
)
def run(config: ConfigOption = None, as_json: JsonOption = False) -> None:
    """Sao lưu ngay: cơ sở dữ liệu, cấu hình, dữ liệu thô và kết quả. Chạy được cả khi tắt
    sao lưu tự động (`backup.enabled: false`)."""

    def action(result: CommandResult) -> None:
        with open_app(config) as context:
            context.repository.migrate()
            done = context.backup()
        result.items.append({"snapshot_id": done.snapshot_id, "files": done.files})
        result.lines.append(f"Đã sao lưu snapshot {done.snapshot_id} ({done.files} file)")

    run_with_disclaimer("backup_run", as_json=as_json, action=action)


@commands.command(
    "list",
    help=bilingual(
        "Các snapshot trong kho, cũ nhất trước.",
        "Snapshots in the repository, oldest first.",
    ),
)
def list_(config: ConfigOption = None, as_json: JsonOption = False) -> None:
    """Các snapshot trong kho, cũ nhất trước."""

    def action(result: CommandResult) -> None:
        with open_app(config) as context:
            found = context.backup_store().list()
        if not found:
            result.lines.append("Kho chưa có snapshot nào")
        for info in found:
            result.items.append(
                {"snapshot_id": info.snapshot_id, "created_at": info.created_at.isoformat()}
            )
            result.lines.append(f"{info.snapshot_id}  {info.created_at:%Y-%m-%d %H:%M}")

    run_with_disclaimer("backup_list", as_json=as_json, action=action)


@commands.command(
    help=bilingual(
        "Khôi phục một snapshot vào thư mục mới và đối chiếu từng file với `manifest.json`. "
        "Lệnh không bao giờ ghi đè dữ liệu đang dùng.",
        "Restore a snapshot into a new directory and check every file against "
        "`manifest.json`. It never overwrites data in use.",
    )
)
def restore(
    to: Annotated[
        Path,
        typer.Option(
            "--to",
            help=bilingual(
                "Thư mục đích; phải chưa có hoặc rỗng.",
                "Target directory; must not exist or must be empty.",
            ),
        ),
    ],
    snapshot: Annotated[
        str | None,
        typer.Option(
            "--snapshot",
            help=bilingual(
                "Mã snapshot (mặc định: mới nhất).", "Snapshot id (default: the latest)."
            ),
        ),
    ] = None,
    config: ConfigOption = None,
    as_json: JsonOption = False,
) -> None:
    """Khôi phục một snapshot vào thư mục mới và đối chiếu từng file với `manifest.json`.

    Lệnh không bao giờ ghi đè dữ liệu đang dùng.
    """

    def action(result: CommandResult) -> None:
        with open_app(config) as context:
            done = run_restore(store=context.backup_store(), to=to, snapshot_id=snapshot)
        result.items.append(
            {"snapshot_id": done.snapshot_id, "files": done.files, "target": str(done.target)}
        )
        result.lines.append(
            f"Đã khôi phục snapshot {done.snapshot_id} ({done.files} file, khớp manifest.json) "
            f"vào {done.target}"
        )

    run_with_disclaimer("backup_restore", as_json=as_json, action=action)


@commands.command(
    help=bilingual(
        "Kiểm tra toàn vẹn của kho (`restic check`).",
        "Check the integrity of the repository (`restic check`).",
    )
)
def verify(config: ConfigOption = None, as_json: JsonOption = False) -> None:
    """Kiểm tra toàn vẹn của kho (`restic check`)."""

    def action(result: CommandResult) -> None:
        with open_app(config) as context:
            store = context.backup_store()
            store.check()
            count = len(store.list())
        result.items.append({"snapshots": count})
        result.lines.append(f"Kho toàn vẹn, có {count} snapshot")

    run_with_disclaimer("backup_verify", as_json=as_json, action=action)


def register(app: typer.Typer) -> None:
    app.add_typer(commands, name="backup")
