"""Safe mode: khi nào bật, dùng trạng thái nào thay thế, và cách thoát (FR-037).

Safe mode chỉ đổi theo hướng giảm rủi ro: áp dụng từ phiên kế tiếp, quay về trạng thái đã được duyệt
trước đó, và chỉ người dùng mới thoát được. Quy tắc ở `contracts/monitoring.md`.
"""

from collections.abc import Collection, Mapping, Sequence
from datetime import date, datetime

from stock_analysis.backtest.drift import FORECAST_PREFIX
from stock_analysis.config.schema import AppConfig
from stock_analysis.core.errors import ConfigError
from stock_analysis.core.learned import (
    LearnedState,
    SafeModeEvent,
    StateEvent,
    previous_state,
    safe_mode_at,
)
from stock_analysis.core.ports import MonitorRepository


def safe_mode_enabled(config: AppConfig) -> bool:
    """Safe mode chỉ có nghĩa khi hệ thống có trạng thái học để quay về."""
    return config.learning.enabled and config.monitoring.safe_mode.enabled


def trigger_keys(
    *, revisions: Sequence[str], persistent: Mapping[str, date], anomalies: Collection[str]
) -> tuple[str, ...]:
    """Khóa của các sự kiện đủ để bật safe mode.

    `revisions` là khóa các lần nguồn sửa giá; `persistent` là phiên bắt đầu chuỗi vượt ngưỡng của
    từng số đo; `anomalies` là các số đo dự báo vượt ngưỡng trong phiên. Drift dù nhiều đến đâu cũng
    không đủ nếu dự báo không bất thường.
    """
    starts = {start for name, start in persistent.items() if not name.startswith(FORECAST_PREFIX)}
    drift = sorted(f"drift_anomaly:{start.isoformat()}" for start in starts) if anomalies else []
    return (*revisions, *drift)


def in_safe_mode(events: Sequence[SafeModeEvent]) -> SafeModeEvent | None:
    """Lần bật chưa được thoát, kể cả khi chưa tới phiên áp dụng."""
    return events[-1] if events and events[-1].kind == "enter" else None


def should_enter(
    keys: Collection[str],
    *,
    seen: Collection[str],
    events: Sequence[SafeModeEvent],
    enabled: bool,
) -> bool:
    """Có khóa chưa từng thấy, safe mode đang được phép và chưa bật."""
    return enabled and in_safe_mode(events) is None and any(key not in seen for key in keys)


def safe_mode_in_effect(
    repository: MonitorRepository, config: AppConfig, *, at: datetime, as_of: date
) -> SafeModeEvent | None:
    """Lần bật safe mode áp dụng cho dự báo của ngày `as_of`, tạo lúc `at`."""
    if not safe_mode_enabled(config):
        return None
    return safe_mode_at(repository.load_safe_mode_events(), at=at, as_of=as_of)


def fallback_state(
    config: AppConfig,
    states: Sequence[LearnedState],
    events: Sequence[StateEvent],
    entered: SafeModeEvent,
    *,
    as_of: date,
    model_spec_version: str,
) -> LearnedState | None:
    """Trạng thái dùng thay trong safe mode; `None` là trọng số khởi tạo, chưa hiệu chỉnh.

    Chọn theo thời điểm bật, nên bản được duyệt trong lúc safe mode không làm đổi bản dự phòng.
    """
    if config.monitoring.safe_mode.fallback == "equal_weights":
        return None
    return previous_state(
        states, events, at=entered.at, as_of=as_of, model_spec_version=model_spec_version
    )


def resume(repository: MonitorRepository, *, actor: str, reason: str, now: datetime) -> None:
    """Thoát safe mode theo xác nhận của người dùng.

    Mọi sự kiện thấy đến lúc này coi như đã được xem xét, nên không bật lại safe mode.
    """
    if not reason.strip():
        raise ConfigError("Cần nêu lý do thoát safe mode")
    if in_safe_mode(repository.load_safe_mode_events()) is None:
        raise ConfigError("Hệ thống không ở safe mode")
    reviewed = {
        event.key
        for kind in ("data_revised", "drift_anomaly")
        for event in repository.load_monitor_events(kind)
    }
    repository.save_safe_mode_event(
        SafeModeEvent(
            kind="exit",
            actor=actor,
            reason=reason.strip(),
            effective_from=now.date(),
            keys=tuple(sorted(reviewed)),
            at=now,
        )
    )
