"""Mức của từng loại cảnh báo (F10.03).

Mức `alert` chặn promotion và là mức tối thiểu mặc định của thông báo đẩy.
"""

from collections.abc import Mapping
from typing import Literal

from stock_analysis.core.models import AlertKind

AlertSeverity = Literal["info", "warn", "alert"]

# Thứ tự tăng dần.
_ORDER: tuple[AlertSeverity, ...] = ("info", "warn", "alert")

SEVERITIES: Mapping[AlertKind, AlertSeverity] = {
    "pipeline_failed": "alert",
    "pipeline_missed": "alert",
    "data_stale": "alert",
    "backup_failed": "alert",
    "quality_blocked": "alert",
    "safe_mode": "alert",
    "degradation": "alert",
    "disk_high": "warn",
    "source_fallback": "warn",
    "reconcile_failed": "warn",
    "refit_rejected": "warn",
    "approval_overdue": "warn",
    "data_revised": "warn",
    "drift": "warn",
    "degradation_warn": "warn",
    "challenger_failed": "warn",
    "training_failed": "warn",
    "notify_failed": "warn",
    "extra_data_missing": "info",
}


def severity_of(kind: AlertKind) -> AlertSeverity:
    return SEVERITIES[kind]


def at_least(level: AlertSeverity, minimum: AlertSeverity) -> bool:
    """Mức `level` có từ `minimum` trở lên không."""
    return _ORDER.index(level) >= _ORDER.index(minimum)
