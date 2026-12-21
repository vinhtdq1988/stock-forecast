"""Cơ sở dữ liệu giả có sẵn dự báo ở các phiên cũ, để chấm điểm (dựa trên `backtest_world`).

Dựng một lần rồi sao chép thư mục cho từng test. Dữ liệu giá chạy đến 29/04/2020, nên dự báo ở
đầu tháng 2 đã đáo hạn cả hai khung, còn dự báo ngày 28/04 thì chưa. Đồng hồ giả đặt vào tối
của ngày dự báo, nên các dự báo này là dự báo thật (`live_eligible`).
"""

import shutil
from datetime import date, datetime, time
from pathlib import Path
from typing import Any

import pandas as pd
import yaml

from stock_analysis.adapters.storage.sqlite.repository import SqliteRepository
from stock_analysis.config.loader import load_config
from stock_analysis.core import run_context
from stock_analysis.core.bar_merge import merge_bars
from stock_analysis.pipeline.analyze import run_analyze
from stock_analysis.pipeline.evaluate import EvaluateResult, run_evaluate
from tests.helpers.backtest_world import (
    NOW,
    ROOT,
    BacktestWorld,
    calendar,
    create_backtest_world,
    overrides,
)
from tests.helpers.clock import VIETNAM, FakeClock

# Hai phiên đầu đáo hạn cả h5 và h20; phiên cuối chưa đáo hạn khung nào.
FORECAST_DAYS = (date(2020, 2, 3), date(2020, 2, 12), date(2020, 2, 19), date(2020, 4, 28))
SYMBOLS = ("AAA", "BBB")
HORIZONS = ("h5", "h20")
LAST_DATA_DAY = date(2020, 4, 29)  # 30/04 là ngày lễ


def analyze_day(world: BacktestWorld, day: date, *, at: datetime | None = None) -> None:
    """Chạy phân tích cho `day` như thể lúc `at` (mặc định: 20:00 cùng ngày), rồi trả đồng hồ."""
    world.clock.set(at or datetime.combine(day, time(20, 0), tzinfo=VIETNAM))
    run_context.start_run()  # như một lệnh mới, không dùng lại run_id cũ
    context = world.context()
    run_analyze(
        context.analysis_setup(),
        repository=world.repository,
        calendar=calendar(),
        clock=world.clock,
        manual=context.manual_actions(),
        as_of=day,
    )
    world.clock.set(NOW)


def build_template(directory: Path) -> Path:
    world = create_backtest_world(directory)
    for day in FORECAST_DAYS:
        analyze_day(world, day)
    world.repository.close()
    return directory


def copy_world(template: Path, directory: Path) -> BacktestWorld:
    """Bản sao của mẫu, với cấu hình trỏ vào thư mục mới."""
    shutil.copytree(template, directory)
    config_file = directory / "config.yaml"
    config_file.write_text(yaml.safe_dump(overrides(directory)), encoding="utf-8")
    config = load_config(config_file, base_dir=ROOT, env={})
    repository = SqliteRepository(directory / "db.sqlite")
    repository.migrate()
    return BacktestWorld(directory, config_file, config, repository, FakeClock(NOW))


def evaluate(world: BacktestWorld, **changes: Any) -> EvaluateResult:
    """Chấm điểm như một lệnh mới."""
    run_context.start_run()
    arguments: dict[str, Any] = {
        "repository": world.repository,
        "calendar": calendar(),
        "clock": world.clock,
        "reports_dir": world.directory / "reports",
        **changes,
    }
    return run_evaluate(world.context().analysis_setup(), **arguments)


def revise_close(world: BacktestWorld, symbol: str, day: date, factor: float) -> None:
    """Nguồn sửa giá của một phiên cũ: nhân bốn mức giá với `factor`."""
    stored = world.repository.load_bars(symbol)
    row = stored[stored["date"] == pd.Timestamp(day)].copy()
    for column in ("open", "high", "low", "close"):
        row[column] = row[column] * factor
    world.repository.save_symbol_prices(symbol, merge_bars(stored, row), None)


def quality_run_id(world: BacktestWorld, symbol: str) -> str:
    """Lần `quality` gần nhất của mã; vấn đề chất lượng được lưu kèm mã này."""
    [*_, last] = world.repository.list_runs(step="quality", symbol=symbol, status="ok")
    return last.run_id


def count(world: BacktestWorld, table: str) -> int:
    # `table` là hằng số trong test, không lấy từ dữ liệu vào.
    row = world.repository.connection.execute(f"SELECT count(*) FROM {table}").fetchone()
    return int(row[0])
