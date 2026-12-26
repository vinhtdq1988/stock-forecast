"""Giá trị mới của `RunStatus` và `AlertKind` (US4, US6); giá trị cũ không đổi."""

from typing import get_args

from stock_analysis.core.models import AlertKind, RunStatus


def test_run_status_has_blocked_and_keeps_the_old_values() -> None:
    assert set(get_args(RunStatus)) == {"ok", "skipped", "waiting", "failed", "blocked"}


def test_alert_kind_has_the_new_kinds_and_keeps_the_old_ones() -> None:
    kinds = set(get_args(AlertKind))

    old = {"pipeline_failed", "pipeline_missed", "data_stale", "disk_high", "backup_failed"}
    us4 = {"quality_blocked", "source_fallback", "reconcile_failed"}
    us6 = {"refit_rejected", "approval_overdue", "data_revised", "drift", "safe_mode"}
    phase3 = {
        "degradation",
        "degradation_warn",
        "challenger_failed",
        "training_failed",
        "notify_failed",
        "extra_data_missing",
    }
    assert kinds == old | us4 | us6 | phase3
