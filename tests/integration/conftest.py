"""Fixture cho test lệnh: chạy trong thư mục dự án, ghi vào thư mục tạm, đồng hồ cố định."""

from collections.abc import Callable
from datetime import datetime
from pathlib import Path

import pytest

from stock_analysis.cli import composition
from tests.helpers.clock import FakeClock

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def fixed_clock(monkeypatch: pytest.MonkeyPatch, clock: FakeClock) -> Callable[[datetime], None]:
    """Thay đồng hồ thật của lệnh bằng đồng hồ giả; gọi hàm trả về để đổi giờ."""
    monkeypatch.chdir(ROOT)
    monkeypatch.setattr(composition, "SystemClock", lambda timezone: clock)
    return clock.set
