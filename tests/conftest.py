"""Fixture dùng chung: thư mục làm việc tạm, cấu hình tạm và đồng hồ giả."""

from collections.abc import Iterator
from datetime import datetime
from pathlib import Path

import pytest
import yaml

from stock_analysis.core import run_context
from tests.helpers.clock import VIETNAM, FakeClock

# Ngày cuối của đoạn liên tục trong dữ liệu mẫu, sau giờ file CafeF thường ra.
DEFAULT_NOW = datetime(2024, 6, 28, 22, 0, tzinfo=VIETNAM)


@pytest.fixture(autouse=True)
def clean_run_context() -> Iterator[None]:
    """Mỗi test bắt đầu không có `run_id`. Test gọi lệnh để lại `run_id` trong tiến trình, khiến
    test sau chạy hai lần với cùng một `run_id`."""
    token = run_context._current.set(None)
    yield
    run_context._current.reset(token)


@pytest.fixture
def workdir(tmp_path: Path) -> Path:
    """Thư mục tạm cho cơ sở dữ liệu, kho thô, báo cáo và nhật ký của một test."""
    path = tmp_path / "work"
    path.mkdir()
    return path


@pytest.fixture
def temp_config(workdir: Path) -> Path:
    """File ghi đè (dùng như `--config`) chuyển mọi nơi ghi dữ liệu vào `workdir`."""
    override = {
        "storage": {
            "db_path": (workdir / "db" / "stock_analysis.sqlite").as_posix(),
            "raw_dir": (workdir / "raw").as_posix(),
            "artifacts_dir": (workdir / "artifacts").as_posix(),
        },
        "logging": {"dir": (workdir / "logs").as_posix()},
    }
    path = workdir / "test_config.yaml"
    path.write_text(yaml.safe_dump(override), encoding="utf-8")
    return path


@pytest.fixture
def clock() -> FakeClock:
    """Đồng hồ giả đặt tại `DEFAULT_NOW`, giờ Việt Nam."""
    return FakeClock(DEFAULT_NOW)
