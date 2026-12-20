"""Fixture dùng chung: thư mục làm việc tạm, cấu hình tạm và đồng hồ giả."""

from datetime import datetime
from pathlib import Path

import pytest
import yaml

from tests.helpers.clock import VIETNAM, FakeClock

# Ngày cuối của đoạn liên tục trong dữ liệu mẫu, sau giờ file CafeF thường ra.
DEFAULT_NOW = datetime(2024, 6, 28, 22, 0, tzinfo=VIETNAM)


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
