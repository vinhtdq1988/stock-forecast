"""`sa schedule install`, `remove` và `status`: tác vụ gọi `sa run auto` định kỳ."""

import shutil
import sys
from pathlib import Path

import typer

from stock_analysis.cli.composition import AppContext, open_app
from stock_analysis.cli.output import CommandResult, ConfigOption, JsonOption, run_command
from stock_analysis.core.errors import ConfigError
from stock_analysis.core.models import ALL_SYMBOLS, RunRecord
from stock_analysis.core.ports import JobSpec
from stock_analysis.pipeline.health import INSTALL_STEP

commands = typer.Typer(help="Lịch chạy tự động (Windows Task Scheduler).", no_args_is_help=True)


def _sa_program() -> Path:
    """Đường dẫn tuyệt đối của `sa`: chương trình đang chạy, nếu không thì tìm trong PATH."""
    candidates = [sys.argv[0]] if Path(sys.argv[0]).stem.lower() == "sa" else []
    for candidate in [*candidates, "sa"]:
        found = shutil.which(candidate)
        if found is not None:
            return Path(found).resolve()
    raise ConfigError("Không tìm thấy chương trình `sa`; hãy chạy lệnh này bằng `uv run sa`")


def _record_first_install(context: AppContext, run_id: str, message: str) -> None:
    """Lần cài đầu là mốc bắt đầu đếm phiên bị lỡ của `sa health`."""
    context.repository.migrate()
    if context.repository.list_runs(step=INSTALL_STEP):
        return
    now = context.clock.now()
    context.repository.save_run(
        RunRecord(
            run_id=run_id,
            step=INSTALL_STEP,
            symbol=ALL_SYMBOLS,
            trigger="manual",
            status="ok",
            started_at=now,
            finished_at=now,
            message=message,
        )
    )


@commands.command()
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
            _record_first_install(context, result.run_id, message)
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


@commands.command()
def remove(config: ConfigOption = None, as_json: JsonOption = False) -> None:
    """Gỡ tác vụ."""

    def action(result: CommandResult) -> None:
        with open_app(config) as context:
            removed = context.job_scheduler().remove()
            result.items.append({"removed": removed})
            result.lines.append("Đã gỡ tác vụ" if removed else "Không có tác vụ nào để gỡ")

    run_command("schedule_remove", as_json=as_json, action=action)


@commands.command()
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
