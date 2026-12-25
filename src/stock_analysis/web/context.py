"""Những gì dashboard cần từ bên ngoài, dưới dạng port. Không biết framework web."""

from collections.abc import Callable
from contextlib import AbstractContextManager
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from stock_analysis.config.schema import AppConfig
from stock_analysis.core.calendar import TradingCalendar
from stock_analysis.core.ports import (
    Clock,
    ExperimentRepository,
    ReportRepository,
)
from stock_analysis.reporting.locales import Locales
from stock_analysis.web.banner import Banner, build_banner
from stock_analysis.web.settings import DashboardCredentials


class DashboardRepository(ReportRepository, ExperimentRepository, Protocol):
    """Kho mà các trang và API đọc."""


@dataclass(frozen=True)
class DashboardContext:
    """`open_repository` mở một kết nối chỉ đọc cho **một** yêu cầu rồi đóng lại.

    `credentials` là `None` khi chạy không cần đăng nhập.
    """

    open_repository: Callable[[], AbstractContextManager[DashboardRepository]]
    config: AppConfig
    calendar: TradingCalendar
    clock: Clock
    locales: Locales
    reports_dir: Path
    current_version: str
    credentials: DashboardCredentials | None

    def banner(self, repository: DashboardRepository) -> Banner:
        """Banner sức khỏe, tính lúc xem."""
        return build_banner(
            repository=repository,
            config=self.config,
            calendar=self.calendar,
            clock=self.clock,
            current_version=self.current_version,
        )
