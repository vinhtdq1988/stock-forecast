"""`sa schedule install`, `remove` và `status`: tác vụ gọi `sa run auto` định kỳ."""

import shutil
import sys
from pathlib import Path

import typer

from stock_analysis.cli.composition import open_app
from stock_analysis.cli.help_text import bilingual
from stock_analysis.cli.output import CommandResult, ConfigOption, JsonOption, run_command
from stock_analysis.core.errors import ConfigError
from stock_analysis.core.ports import JobSpec
from stock_analysis.pipeline.install_marker import record_first_install

commands = typer.Typer(
    help=bilingual(
        "Lịch chạy tự động (Windows Task Scheduler).",
        "Automatic run schedule (Windows Task Scheduler).",
    ),
    no_args_is_help=True,
)


def _sa_program() -> Path:
    """Đường dẫn tuyệt đối của `sa`: chương trình đang chạy, nếu không thì tìm trong PATH."""
    candidates = [sys.argv[0]] if Path(sys.argv[0]).stem.lower() == "sa" else []
    for candidate in [*candidates, "sa"]:
        found = shutil.which(candidate)
        if found is not None:
            return Path(found).resolve()
    raise ConfigError("Không tìm thấy chương trình `sa`; hãy chạy lệnh này bằng `uv run sa`")


@commands.command(
    help=bilingual(
        "Tạo hoặc thay tác vụ. Chạy từ thư mục gốc của dự án.",
        "Create or replace the task. Run from the project root.",
    )
)
def install(config: ConfigOption = None, as_json: JsonOption = False) -> None:
    """Tạo hoặc thay tác vụ. Chạy từ thư mục gốc của dự án."""

    def action(result: CommandResult) -> None:
        with open_app(config) as context:
            schedule = context.config.schedule
            extra = () if config is None else ("--config", str(config.resolve()))
            spec = JobSpec(
                program=_sa_program(),
                arguments=("run", "auto", *extra),
                working_dir=context.base_dir.resolve(),
                interval_minutes=schedule.retry_minutes,
                wake_to_run=schedule.wake_to_run,
            )
            context.job_scheduler().install(spec)
            message = f"Đã cài tác vụ chạy mỗi {spec.interval_minutes} phút từ {spec.working_dir}"
            context.repository.migrate()
            record_first_install(
                context.repository, context.clock, run_id=result.run_id, message=message
            )
            result.items.append(
                {
                    "installed": True,
                    "program": str(spec.program),
                    "working_dir": str(spec.working_dir),
                    "interval_minutes": spec.interval_minutes,
                }
            )
            result.lines.append(message)

    run_command("schedule_install", as_json=as_json, action=action)


@commands.command(help=bilingual("Gỡ tác vụ.", "Remove the task."))
def remove(config: ConfigOption = None, as_json: JsonOption = False) -> None:
    """Gỡ tác vụ."""

    def action(result: CommandResult) -> None:
        with open_app(config) as context:
            removed = context.job_scheduler().remove()
            result.items.append({"removed": removed})
            result.lines.append("Đã gỡ tác vụ" if removed else "Không có tác vụ nào để gỡ")

    run_command("schedule_remove", as_json=as_json, action=action)


@commands.command(help=bilingual("Xem tác vụ đã cài.", "Show the installed task."))
def status(config: ConfigOption = None, as_json: JsonOption = False) -> None:
    """Xem tác vụ đã cài."""

    def action(result: CommandResult) -> None:
        with open_app(config) as context:
            found = context.job_scheduler().status()
            result.items.append({"installed": found.installed, "description": found.description})
            result.lines.append(
                f"Đã cài: {found.description}" if found.installed else "Chưa cài tác vụ"
            )

    run_command("schedule_status", as_json=as_json, action=action)


def register(app: typer.Typer) -> None:
    app.add_typer(commands, name="schedule")
