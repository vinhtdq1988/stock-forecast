"""Kho giám sát: tham chiếu drift, số đo mỗi phiên, sự kiện safe mode (US6)."""

from datetime import UTC, date, datetime
from pathlib import Path

import pytest

from stock_analysis.adapters.storage.sqlite.repository import SqliteRepository
from stock_analysis.core.learned import DriftReference, MonitorEvent, SafeModeEvent

NOW = datetime(2026, 12, 1, 15, tzinfo=UTC)
DAY = date(2026, 12, 1)


@pytest.fixture
def repository(tmp_path: Path) -> SqliteRepository:
    found = SqliteRepository(tmp_path / "test.db")
    found.migrate()
    return found


def reference(threshold: float, spec: str = "spec") -> DriftReference:
    return DriftReference(
        model_spec_version=spec,
        date_from=date(2020, 1, 1),
        date_to=date(2024, 12, 31),
        payload={"feature:ret_1": {"threshold": threshold}},
        created_at=NOW,
    )


def test_a_new_reference_keeps_the_old_one(repository: SqliteRepository) -> None:
    assert repository.latest_drift_reference("spec") is None
    repository.save_drift_reference(reference(0.1))
    repository.save_drift_reference(reference(0.2))
    repository.save_drift_reference(reference(0.9, "other"))

    latest = repository.latest_drift_reference("spec")

    assert latest is not None
    assert latest.payload == {"feature:ret_1": {"threshold": 0.2}}
    count = repository.connection.execute("SELECT count(*) FROM drift_references").fetchone()[0]
    assert count == 3


def test_measures_are_read_back_by_kind(repository: SqliteRepository) -> None:
    measure = MonitorEvent(
        kind="measure", key="2026-12-01", session=DAY, payload={"x": 1.5}, at=NOW
    )
    revised = MonitorEvent(kind="data_revised", key="VCB:a", session=DAY, payload={}, at=NOW)
    repository.save_monitor_events([measure, revised])

    [found] = repository.load_monitor_events("measure")

    assert found.model_copy(update={"event_id": None}) == measure
    assert [e.key for e in repository.load_monitor_events()] == ["2026-12-01", "VCB:a"]


def test_safe_mode_events_are_read_back_in_order(repository: SqliteRepository) -> None:
    enter = SafeModeEvent(
        kind="enter",
        actor="system",
        reason="nguồn sửa giá",
        effective_from=DAY,
        keys=("VCB:a",),
        at=NOW,
    )
    leave = enter.model_copy(update={"kind": "exit", "actor": "vinh", "reason": "đã xem"})
    repository.save_safe_mode_event(enter)
    repository.save_safe_mode_event(leave)

    found = repository.load_safe_mode_events()

    assert [e.model_copy(update={"event_id": None}) for e in found] == [enter, leave]
