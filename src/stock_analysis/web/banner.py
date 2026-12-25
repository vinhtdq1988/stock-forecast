"""Banner sức khỏe của dashboard, tính **lúc xem** (FR-016).

Banner không đọc cảnh báo đã lưu để biết dữ liệu có cũ không: nếu cả pipeline chết, không còn gì ghi
cảnh báo, nhưng đồng hồ vẫn chạy. Vì vậy độ tươi dữ liệu và phiên bị lỡ được so với đồng hồ hiện
tại và lịch giao dịch mỗi lần có người xem.
"""

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Protocol

from stock_analysis.config.schema import AppConfig
from stock_analysis.core.calendar import TradingCalendar
from stock_analysis.core.learned import SafeModeEvent
from stock_analysis.core.ports import AlertRepository, AnalysisRepository, Clock
from stock_analysis.pipeline.auto_decision import target_session
from stock_analysis.pipeline.daily import STEP as DAILY_STEP
from stock_analysis.pipeline.health import collect_health
from stock_analysis.pipeline.monitor import safe_mode_condition, waiting_approvals
from stock_analysis.pipeline.safe_mode import in_safe_mode, safe_mode_enabled


class BannerRepository(AnalysisRepository, AlertRepository, Protocol):
    """Những gì banner cần: nhật ký chạy, dữ liệu giá và cảnh báo đang mở."""


@dataclass(frozen=True)
class OpenAlert:
    """Một cảnh báo đang mở, đủ để hiện trên banner."""

    kind: str
    subject: str
    message: str


@dataclass(frozen=True)
class Banner:
    """Những gì người xem cần biết trước khi tin vào số liệu.

    `sessions_behind`: số phiên giao dịch mà dữ liệu giá mới nhất đang chậm so với phiên đáng lẽ
    đã có. `stale` đúng khi chậm hơn `monitoring.data_stale_sessions` (cùng quy tắc với bước
    `monitor`). `missed`: các phiên bị lỡ, chỉ gồm ngày giao dịch. `safe_mode`: lần bật safe mode
    chưa được thoát; `alerts` khi đó luôn có một cảnh báo `safe_mode`.
    """

    latest_data: date | None
    expected_session: date | None
    sessions_behind: int
    stale: bool
    missed: tuple[date, ...]
    alerts: tuple[OpenAlert, ...]
    pending_approvals: int
    safe_mode: SafeModeEvent | None = None

    @property
    def healthy(self) -> bool:
        return not (self.stale or self.missed or self.alerts or self.safe_mode)


def _last_complete_session(repository: AnalysisRepository) -> date | None:
    """Phiên gần nhất mà bước `daily` đã ghi `ok`: mốc để chỉ xét các phiên sau đó."""
    done = [
        run.target_session
        for run in repository.list_runs(step=DAILY_STEP)
        if run.status == "ok" and run.target_session is not None
    ]
    return max(done, default=None)


def build_banner(
    *,
    repository: BannerRepository,
    config: AppConfig,
    calendar: TradingCalendar,
    clock: Clock,
    current_version: str,
) -> Banner:
    """Dựng banner từ trạng thái hiện tại. Chỉ đọc."""
    health = collect_health(
        repository=repository,
        config=config,
        calendar=calendar,
        clock=clock,
        current_version=current_version,
        since=_last_complete_session(repository),
    )
    expected = target_session(
        clock.now(),
        calendar=calendar,
        first_run_time=config.schedule.first_run_time,
        timezone=config.market_rules.timezone,
    )
    latest = health.latest_data
    behind = 0
    if latest is not None and latest < expected:
        behind = len(calendar.trading_days(latest + timedelta(days=1), expected))
    stale = latest is None or behind > config.monitoring.data_stale_sessions
    alerts = [
        OpenAlert(alert.kind, alert.subject, alert.message) for alert in repository.list_alerts()
    ]
    entered = (
        in_safe_mode(repository.load_safe_mode_events()) if safe_mode_enabled(config) else None
    )
    if entered is not None and all(alert.kind != "safe_mode" for alert in alerts):
        # Bước `monitor` chưa kịp ghi cảnh báo thì banner vẫn phải nói.
        condition = safe_mode_condition(entered)
        alerts.insert(0, OpenAlert(condition.kind, condition.subject, condition.message))
    waiting = {}
    if config.learning.enabled:
        waiting = waiting_approvals(
            repository.load_learned_states(model_spec_version=current_version),
            repository.load_state_events(),
            now=clock.now(),
            calendar=calendar,
        )
    return Banner(
        latest_data=latest,
        expected_session=expected,
        sessions_behind=behind,
        stale=stale,
        missed=tuple(item.session for item in health.sessions if item.missed),
        alerts=tuple(alerts),
        pending_approvals=len(waiting),
        safe_mode=entered,
    )
