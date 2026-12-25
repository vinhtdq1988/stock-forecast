"""Dashboard chạy trong bộ nhớ trên dữ liệu mẫu: không mở cổng, không cần trình duyệt."""

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from fastapi import FastAPI
from fastapi.testclient import TestClient

from stock_analysis.adapters.storage.sqlite.repository import RequestRepository, SqliteRepository
from stock_analysis.config.schema import AppConfig
from stock_analysis.core.calendar import TradingCalendar
from stock_analysis.reporting.locales import load_locales
from stock_analysis.web.app import DashboardContext, create_app
from stock_analysis.web.auth import hash_password
from stock_analysis.web.settings import DashboardCredentials
from tests.helpers.clock import FakeClock
from tests.helpers.pipeline_world import ROOT
from tests.helpers.report_world import (
    GENERATED_AT,
    SPEC,
    config,
    default_forecasts,
    open_repository,
    store,
)

USER = "chu-du-an"
PASSWORD = "Mat-Khau-Mau-Zq81"
API_KEY = "khoa-api-mau-zq81-rat-dai"
SECRET = "khoa-ky-phien-mau-zq81-du-ba-muoi-hai-ky-tu"
# Băm một lần cho cả tiến trình: mỗi lần băm tốn vài chục mili giây.
PASSWORD_HASH = hash_password(PASSWORD)
API_KEY_HASH = hash_password(API_KEY)


@dataclass
class WebWorld:
    """Một dashboard trên `directory`; `clock` là đồng hồ giả mà cả ứng dụng dùng."""

    directory: Path
    config: AppConfig = field(default_factory=config)
    clock: FakeClock = field(default_factory=lambda: FakeClock(GENERATED_AT))
    repositories: list[SqliteRepository] = field(default_factory=list)
    with_login: bool = True

    @property
    def db_path(self) -> Path:
        return self.directory / "db" / "report.sqlite"

    @property
    def reports_dir(self) -> Path:
        return self.directory / "reports"

    def seed(self, **options: Any) -> None:
        """Năm mã × hai khung, đã lưu vào kho."""
        repository = open_repository(self.db_path.parent)
        try:
            store(repository, options.pop("forecasts", None) or default_forecasts(), **options)
        finally:
            repository.close()

    @contextmanager
    def open_repository(self) -> Iterator[SqliteRepository]:
        repository = RequestRepository(self.db_path)
        self.repositories.append(repository)
        try:
            yield repository
        finally:
            repository.close()

    def app(self) -> FastAPI:
        return create_app(
            DashboardContext(
                open_repository=self.open_repository,
                config=self.config,
                calendar=TradingCalendar.from_yaml(ROOT / "config" / "holidays_vn.yaml"),
                clock=self.clock,
                locales=load_locales(),
                reports_dir=self.reports_dir,
                current_version=SPEC,
                credentials=(
                    DashboardCredentials(USER, PASSWORD_HASH, SECRET, API_KEY_HASH)
                    if self.with_login
                    else None
                ),
            )
        )

    def client(self, app: FastAPI | None = None, **options: Any) -> TestClient:
        """Trình duyệt chưa đăng nhập. `https` vì cookie có cờ `Secure`."""
        return TestClient(
            app or self.app(),
            base_url="https://dashboard.test",
            follow_redirects=False,
            **options,
        )

    def signed_in(self, app: FastAPI | None = None, **options: Any) -> TestClient:
        client = self.client(app, **options)
        done = login(client)
        assert done.status_code == 303, done.text
        return client

    def later(self, moment: datetime) -> None:
        self.clock.set(moment)


def login(client: TestClient, user: str = USER, password: str = PASSWORD, **form: str) -> Any:
    return client.post("/login", data={"user": user, "password": password, **form})
