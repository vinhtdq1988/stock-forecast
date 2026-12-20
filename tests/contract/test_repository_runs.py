"""Contract test: nhật ký chạy và phiên bản cấu hình."""

import uuid
from datetime import date, datetime, timedelta
from typing import Any

import pytest
from pydantic import ValidationError

from stock_analysis.core.models import ConfigVersion, RunRecord
from stock_analysis.core.ports import RunRepository
from tests.helpers.clock import VIETNAM

STARTED = datetime(2024, 6, 28, 21, 45, tzinfo=VIETNAM)
RUN_ID = str(uuid.UUID(int=1))


def record(**changes: Any) -> RunRecord:
    values: dict[str, Any] = {
        "run_id": RUN_ID,
        "step": "ingest",
        "symbol": "VCB",
        "trigger": "manual",
        "status": "ok",
        "started_at": STARTED,
    }
    return RunRecord(**{**values, **changes})


def test_saved_record_is_read_back_unchanged(repository: RunRepository) -> None:
    saved = record(
        step="quality",
        target_session=date(2024, 6, 28),
        trigger="auto",
        finished_at=STARTED + timedelta(minutes=1),
        message="xong, có dấu tiếng Việt",
        actions_hash="abc123",
    )
    repository.save_run(saved)

    assert repository.get_run(RUN_ID, "quality", "VCB") == saved
    assert repository.get_run(RUN_ID, "quality", "MBB") is None


def test_saving_the_same_key_updates_the_record(repository: RunRepository) -> None:
    repository.save_run(record(status="waiting"))
    repository.save_run(record(status="failed", message="404"))

    (only,) = repository.list_runs()
    assert (only.status, only.message) == ("failed", "404")


def test_steps_without_a_symbol_use_a_star(repository: RunRepository) -> None:
    repository.save_run(record(step="daily", symbol="*"))

    assert record(step="daily").symbol == "VCB"
    assert repository.get_run(RUN_ID, "daily", "*") is not None


def test_list_filters_and_orders_by_start_time(repository: RunRepository) -> None:
    other = str(uuid.UUID(int=2))
    repository.save_run(record(run_id=other, started_at=STARTED + timedelta(days=1)))
    repository.save_run(record())
    repository.save_run(record(symbol="MBB", status="skipped"))
    repository.save_run(record(step="quality"))

    assert [r.run_id for r in repository.list_runs(step="ingest", symbol="VCB")] == [RUN_ID, other]
    assert [r.symbol for r in repository.list_runs(status="skipped")] == ["MBB"]
    assert len(repository.list_runs(run_id=RUN_ID)) == 3


def test_config_snapshot_is_stored_only_the_first_time(repository: RunRepository) -> None:
    first = ConfigVersion(
        config_version="0123456789ab",
        model_spec_version="ba9876543210",
        snapshot={"labels": {"k": 0.5}, "ghi chú": "đầu tiên"},
        first_seen_at=STARTED,
    )
    again = first.model_copy(update={"snapshot": {}, "first_seen_at": STARTED + timedelta(days=1)})

    assert repository.save_config_version(first) is True
    assert repository.save_config_version(again) is False
    assert repository.get_config_version("0123456789ab") == first
    assert repository.get_config_version("ffffffffffff") is None


@pytest.mark.parametrize(
    "changes",
    [
        {"run_id": "không phải uuid"},
        {"trigger": "cron"},
        {"status": "running"},
        {"symbol": ""},
        {"step": ""},
        {"started_at": datetime(2024, 6, 28, 21, 45)},  # noqa: DTZ001 - cố ý thiếu múi giờ
        {"actions_hash": "abc"},  # chỉ bước quality và adjust mới có
    ],
)
def test_invalid_record_is_rejected(changes: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        record(**changes)
