"""`run_cycle`: một chu kỳ của vòng lặp là `auto` → `monitor` → sao lưu (nếu đến hạn), mỗi phần
cô lập lỗi với phần sau."""

import uuid
from collections.abc import Iterator
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest

from stock_analysis.adapters.storage.sqlite.repository import SqliteRepository
from stock_analysis.config.schema import BackupConfig
from stock_analysis.core.errors import BackupError, LockedError
from stock_analysis.core.models import ALL_SYMBOLS, RunRecord, RunStatus
from stock_analysis.core.ports import SnapshotInfo
from stock_analysis.pipeline.auto import AutoResult
from stock_analysis.pipeline.backup import BackupResult
from stock_analysis.pipeline.cycle import CycleResult, backup_due, run_cycle
from stock_analysis.pipeline.monitor import MonitorResult
from stock_analysis.pipeline.notify import NotifyResult
from tests.helpers.clock import FakeClock

NOW = datetime.fromisoformat("2026-12-21T10:00:00+07:00")
SESSION = date(2026, 12, 18)
ENABLED = BackupConfig(enabled=True, every_hours=24, max_age_hours=36)


@pytest.fixture
def repository(tmp_path: Path) -> Iterator[SqliteRepository]:
    found = SqliteRepository(tmp_path / "db.sqlite")
    found.migrate()
    yield found
    found.close()


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock(NOW)


class Parts:
    """Bốn phần của chu kỳ: ghi lại thứ tự gọi và cho phép báo lỗi theo tên."""

    def __init__(self) -> None:
        self.calls: list[str] = []
        self.fail: dict[str, Exception] = {}

    def auto(self) -> AutoResult:
        return self._run("auto", AutoResult("exit", SESSION, (), "đã xong"))

    def monitor(self) -> MonitorResult:
        return self._run("monitor", MonitorResult("m", SESSION, [], [], []))

    def backup(self) -> BackupResult:
        return self._run("backup", BackupResult(SnapshotInfo("snap-1", NOW), 3))

    def notify(self) -> NotifyResult:
        return self._run("notify", NotifyResult())

    def _run[T](self, name: str, value: T) -> T:
        self.calls.append(name)
        if name in self.fail:
            raise self.fail[name]
        return value


def cycle(
    parts: Parts,
    repository: SqliteRepository,
    clock: FakeClock,
    policy: BackupConfig = ENABLED,
) -> CycleResult:
    return run_cycle(
        auto=parts.auto,
        monitor=parts.monitor,
        backup=parts.backup,
        notify=parts.notify,
        repository=repository,
        clock=clock,
        policy=policy,
        retry_minutes=15,
    )


def save_backup(
    repository: SqliteRepository, finished_at: datetime, status: RunStatus = "ok"
) -> None:
    repository.save_run(
        RunRecord(
            run_id=str(uuid.uuid4()),
            step="backup",
            symbol=ALL_SYMBOLS,
            trigger="auto",
            status=status,
            started_at=finished_at,
            finished_at=finished_at,
            message="snapshot snap-0",
        )
    )


# --- thứ tự và cô lập lỗi ----------------------------------------------------------------------


def test_the_parts_run_in_order_auto_monitor_backup_notify(
    repository: SqliteRepository, clock: FakeClock
) -> None:
    parts = Parts()

    result = cycle(parts, repository, clock)

    assert parts.calls == ["auto", "monitor", "backup", "notify"]
    assert result.ok
    assert result.failures == {}
    assert result.backup is not None
    assert result.backup.snapshot_id == "snap-1"
    assert result.retry_minutes == 15


def test_a_failing_auto_does_not_stop_monitor_and_backup(
    repository: SqliteRepository, clock: FakeClock
) -> None:
    parts = Parts()
    parts.fail["auto"] = LockedError("đang bị khóa")

    result = cycle(parts, repository, clock)

    assert parts.calls == ["auto", "monitor", "backup", "notify"]
    assert not result.ok
    assert set(result.failures) == {"auto"}
    assert "đang bị khóa" in result.failures["auto"]
    assert result.auto is None
    assert result.monitor is not None


def test_a_failing_monitor_does_not_stop_the_backup(
    repository: SqliteRepository, clock: FakeClock
) -> None:
    parts = Parts()
    parts.fail["monitor"] = RuntimeError("hỏng bất ngờ")

    result = cycle(parts, repository, clock)

    assert parts.calls == ["auto", "monitor", "backup", "notify"]
    assert set(result.failures) == {"monitor"}
    assert result.backup is not None


def test_a_failing_backup_keeps_the_auto_result(
    repository: SqliteRepository, clock: FakeClock
) -> None:
    parts = Parts()
    parts.fail["backup"] = BackupError("hết dung lượng")

    result = cycle(parts, repository, clock)

    assert set(result.failures) == {"backup"}
    assert "hết dung lượng" in result.failures["backup"]
    assert result.auto is not None
    assert result.auto.status == "ok"
    assert result.backup is None


def test_every_part_failing_is_still_a_result_not_an_exception(
    repository: SqliteRepository, clock: FakeClock
) -> None:
    parts = Parts()
    parts.fail = {
        "auto": RuntimeError("a"),
        "monitor": RuntimeError("m"),
        "backup": RuntimeError("b"),
        "notify": RuntimeError("n"),
    }

    result = cycle(parts, repository, clock)

    assert set(result.failures) == {"auto", "monitor", "backup", "notify"}


def test_a_failing_notify_keeps_every_other_result(
    repository: SqliteRepository, clock: FakeClock
) -> None:
    parts = Parts()
    parts.fail["notify"] = RuntimeError("hỏng bất ngờ")

    result = cycle(parts, repository, clock)

    assert set(result.failures) == {"notify"}
    assert result.auto is not None
    assert result.monitor is not None
    assert result.backup is not None
    assert result.notify is None


# --- khi nào sao lưu ---------------------------------------------------------------------------


def test_no_backup_while_the_scheduled_backup_is_off(
    repository: SqliteRepository, clock: FakeClock
) -> None:
    parts = Parts()

    result = cycle(parts, repository, clock, BackupConfig(enabled=False))

    assert parts.calls == ["auto", "monitor", "notify"]
    assert result.backup is None
    assert result.ok


def test_no_backup_before_it_is_due(repository: SqliteRepository, clock: FakeClock) -> None:
    save_backup(repository, NOW - timedelta(hours=23))
    parts = Parts()

    cycle(parts, repository, clock)

    assert parts.calls == ["auto", "monitor", "notify"]


def test_backup_runs_once_it_is_due(repository: SqliteRepository, clock: FakeClock) -> None:
    save_backup(repository, NOW - timedelta(hours=24))
    parts = Parts()

    cycle(parts, repository, clock)

    assert parts.calls == ["auto", "monitor", "backup", "notify"]


def test_the_first_backup_is_due_at_once(repository: SqliteRepository, clock: FakeClock) -> None:
    assert backup_due(repository, NOW, every_hours=24)


def test_a_failed_backup_does_not_postpone_the_next_attempt(
    repository: SqliteRepository, clock: FakeClock
) -> None:
    save_backup(repository, NOW - timedelta(hours=1), status="failed")

    assert backup_due(repository, NOW, every_hours=24)


def test_only_the_latest_successful_backup_counts(
    repository: SqliteRepository, clock: FakeClock
) -> None:
    save_backup(repository, NOW - timedelta(days=5))
    save_backup(repository, NOW - timedelta(hours=2))

    assert not backup_due(repository, NOW, every_hours=24)
