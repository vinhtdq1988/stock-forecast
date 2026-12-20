"""Fixture chung cho contract test: mỗi test chạy trên mọi bản cài đặt của `repository`."""

from collections.abc import Iterator
from pathlib import Path

import pytest

from stock_analysis.adapters.storage.sqlite.repository import SqliteRepository

# Thêm tên backend ở đây khi có bản cài đặt mới, ví dụ PostgreSQL ở Phase 2.
BACKENDS = ("sqlite",)


@pytest.fixture(params=BACKENDS)
def repository(request: pytest.FixtureRequest, tmp_path: Path) -> Iterator[SqliteRepository]:
    """Kho dữ liệu trống, đã tạo bảng."""
    store = SqliteRepository(tmp_path / f"{request.param}.db")
    store.migrate()
    yield store
    store.close()
