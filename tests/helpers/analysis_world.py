"""Pipeline đã nạp, kiểm tra và điều chỉnh dữ liệu mẫu, sẵn để phân tích.

Dựng một lần rồi sao chép thư mục cho từng test, vì nạp dữ liệu mất vài giây.
"""

import shutil
from datetime import datetime
from pathlib import Path

from stock_analysis.cli.composition import AppContext, load_builtin_plugins
from stock_analysis.config.version import read_versioned_files
from stock_analysis.pipeline.adjust import run_adjust
from stock_analysis.pipeline.quality import run_quality
from tests.helpers.clock import VIETNAM
from tests.helpers.pipeline_world import ROOT, World, create_world


def check_and_adjust(world: World, symbols: list[str] | None = None) -> None:
    for run in (run_quality, run_adjust):
        run(
            world.sources(),
            repository=world.repository,
            config=world.config,
            calendar=world.calendar,
            clock=world.clock,
            reports_dir=world.reports,
            symbols=symbols,
        )


def build_template(directory: Path) -> Path:
    world = create_world(directory)
    world.ingest()
    check_and_adjust(world)
    world.repository.close()
    return directory


def copy_world(template: Path, directory: Path) -> World:
    shutil.copytree(template, directory, dirs_exist_ok=True)
    world = create_world(directory)
    # `create_world` đặt đồng hồ về trước lúc nạp; chuyển qua sau lúc kiểm tra.
    world.clock.set(datetime(2026, 12, 18, 23, tzinfo=VIETNAM))
    return world


def app_context(world: World) -> AppContext:
    """Ngữ cảnh của lệnh, dùng kho và đồng hồ giả của `world`."""
    load_builtin_plugins()
    return AppContext(
        config=world.config,
        files=read_versioned_files(world.config, base_dir=ROOT),
        clock=world.clock,
        repository=world.repository,
        base_dir=ROOT,
    )
