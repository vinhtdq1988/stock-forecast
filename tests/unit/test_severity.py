"""Mức của từng loại cảnh báo, theo bảng trong `plan.md` của spec 003."""

from typing import get_args

import pytest

from stock_analysis.core.models import AlertKind
from stock_analysis.core.severity import SEVERITIES, at_least, severity_of

EXPECTED = {
    "alert": {
        "pipeline_failed",
        "pipeline_missed",
        "data_stale",
        "backup_failed",
        "quality_blocked",
        "safe_mode",
        "degradation",
    },
    "warn": {
        "disk_high",
        "source_fallback",
        "reconcile_failed",
        "refit_rejected",
        "approval_overdue",
        "data_revised",
        "drift",
        "degradation_warn",
        "challenger_failed",
        "training_failed",
        "notify_failed",
    },
    "info": {"extra_data_missing"},
}


def test_every_alert_kind_has_a_level() -> None:
    assert set(SEVERITIES) == set(get_args(AlertKind))


@pytest.mark.parametrize("level", EXPECTED)
def test_the_levels_match_the_table_of_the_plan(level: str) -> None:
    assert {kind for kind in get_args(AlertKind) if severity_of(kind) == level} == EXPECTED[level]


def test_levels_are_ordered_info_warn_alert() -> None:
    assert at_least("alert", "warn")
    assert at_least("warn", "warn")
    assert not at_least("warn", "alert")
    assert not at_least("info", "warn")
