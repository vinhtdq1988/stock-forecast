"""Những gì dashboard cần từ bên ngoài, dưới dạng port. Không biết framework web."""

import logging
from collections.abc import Callable, Mapping
from contextlib import AbstractContextManager
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

from stock_analysis.config.overlay import apply_overlay
from stock_analysis.config.schema import AppConfig
from stock_analysis.core.calendar import TradingCalendar
from stock_analysis.core.challenger import promotion_at
from stock_analysis.core.errors import ConfigError
from stock_analysis.core.ports import (
    ChallengerRepository,
    Clock,
    ExperimentRepository,
    ReportRepository,
)
from stock_analysis.pipeline.ingest import latest_session
from stock_analysis.reporting.locales import Locales
from stock_analysis.web.banner import Banner, build_banner
from stock_analysis.web.settings import DashboardCredentials

logger = logging.getLogger(__name__)


class DashboardRepository(ReportRepository, ExperimentRepository, ChallengerRepository, Protocol):
    """Kho mà các trang và API đọc."""


@dataclass(frozen=True)
class DashboardContext:
    """`open_repository` mở một kết nối chỉ đọc cho **một** yêu cầu rồi đóng lại.

    `credentials` là `None` khi chạy không cần đăng nhập. `champion_version` nhận kho của yêu cầu và
    trả mô hình đang dùng lúc xem; gọi lại mỗi lần, vì promotion có thể có hiệu lực khi máy chủ web
    đang chạy. `overlay_version` cho mã mô hình của một file phủ trên cấu hình hiện tại, và báo
    `ConfigError` khi file phủ không còn hợp lệ.
    """

    open_repository: Callable[[], AbstractContextManager[DashboardRepository]]
    config: AppConfig
    calendar: TradingCalendar
    clock: Clock
    locales: Locales
    reports_dir: Path
    backtests_dir: Path
    champion_version: Callable[[ChallengerRepository], str]
    overlay_version: Callable[[Mapping[str, Any]], str]
    credentials: DashboardCredentials | None

    def champion_config(self, repository: DashboardRepository) -> AppConfig:
        """Cấu hình của champion lúc xem: cấu hình gốc, cộng file phủ của promotion đang có hiệu
        lực. Cần cho phần phụ thuộc `learning`, vì champion có thể tự học dù cấu hình gốc thì không.
        File phủ không còn hợp lệ thì dùng cấu hình gốc, để dashboard vẫn mở được.
        """
        found = promotion_at(
            repository.load_promotions(), latest_session(self.clock, self.calendar, self.config)
        )
        if found is None:
            return self.config
        try:
            return apply_overlay(self.config, found.overlay)
        except ConfigError:
            logger.warning("file phủ của champion %s không hợp lệ", found.new_spec, exc_info=True)
            return self.config

    def banner(self, repository: DashboardRepository) -> Banner:
        """Banner sức khỏe, tính lúc xem."""
        return build_banner(
            repository=repository,
            config=self.champion_config(repository),
            calendar=self.calendar,
            clock=self.clock,
            current_version=self.champion_version(repository),
        )
