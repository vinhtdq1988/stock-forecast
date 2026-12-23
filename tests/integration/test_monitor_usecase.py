"""`run_monitor` trên cơ sở dữ liệu thật: mỗi tình huống một cảnh báo, gom trùng, tự đóng."""

import uuid
from collections.abc import Callable, Iterator
from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import Any

import pytest

from stock_analysis.core import run_context
from stock_analysis.core.models import (
    Alert,
    AlertKind,
    RawFile,
    ReconcileResult,
    ReconcileVerdict,
    RunRecord,
    RunStatus,
)
from stock_analysis.pipeline.monitor import MonitorResult, run_monitor
from stock_analysis.pipeline.session_state import daily_message
from tests.helpers.clock import VIETNAM
from tests.helpers.pipeline_world import World, create_world

FRIDAY, MONDAY = date(2024, 6, 28), date(2024, 7, 1)
VERSION = "abc123def456"


class FakeDisk:
    """`DiskProbe` giả: đổi `percent` giữa các lần chạy."""

    def __init__(self, percent: float = 10.0) -> None:
        self.percent = percent

    def used_percent(self) -> float:
        return self.percent


class Setup:
    def __init__(self, directory: Path) -> None:
        self.world: World = create_world(directory)
        # Máy bật từ thứ Sáu, nên thứ Sáu là phiên đầu được xét.
        schedule = self.world.config.schedule.model_copy(update={"active_from": FRIDAY})
        self.world.config = self.world.config.model_copy(update={"schedule": schedule})
        self.world.clock.set(datetime.combine(MONDAY, time(9, 30), VIETNAM))
        self.disk = FakeDisk()

    def monitor(self, **changes: Any) -> MonitorResult:
        run_context.start_run()
        arguments: dict[str, Any] = {
            "repository": self.world.repository,
            "config": self.world.config,
            "calendar": self.world.calendar,
            "clock": self.world.clock,
            "disk": self.disk,
            "current_version": VERSION,
            "backup_max_age_hours": None,
        }
        return run_monitor(**{**arguments, **changes})

    def alerts(self, kind: AlertKind | None = None, *, everything: bool = False) -> list[Alert]:
        found = self.world.repository.list_alerts(include_resolved=everything)
        return [alert for alert in found if kind is None or alert.kind == kind]

    def add_run(
        self, step: str, status: RunStatus, *, day: date = FRIDAY, text: str | None = None
    ) -> None:
        self.world.clock.advance(timedelta(minutes=1))
        now = self.world.clock.now()
        message = daily_message(VERSION, text or "") if step == "daily" else text
        self.world.repository.save_run(
            RunRecord(
                run_id=str(uuid.uuid4()),
                step=step,
                target_session=day,
                trigger="auto",
                status=status,
                started_at=now,
                finished_at=now,
                message=message,
            )
        )


@pytest.fixture
def setup(tmp_path: Path) -> Iterator[Setup]:
    found = Setup(tmp_path / "world")
    yield found
    found.world.repository.close()


# Mỗi tình huống: (loại cảnh báo, hàm dựng điều kiện, tham số thêm cho `run_monitor`).
Arrange = Callable[[Setup], dict[str, Any]]


def missed(setup: Setup) -> dict[str, Any]:
    return {}  # không có lần chạy nào cho thứ Sáu, và đã qua giờ mở cửa thứ Hai


def failed(setup: Setup) -> dict[str, Any]:
    setup.add_run("daily", "failed", text="VNM: lỗi giả")
    return {}


def stale(setup: Setup) -> dict[str, Any]:
    return {}  # chưa có giá nào


def disk(setup: Setup) -> dict[str, Any]:
    setup.disk.percent = 95
    return {}


def backup(setup: Setup) -> dict[str, Any]:
    setup.add_run("backup", "failed", text="restic: lỗi giả")
    return {"backup_max_age_hours": 36}


SCENARIOS: list[tuple[AlertKind, str, Arrange]] = [
    ("pipeline_missed", "2024-06-28", missed),
    ("pipeline_failed", "2024-06-28", failed),
    ("data_stale", "data", stale),
    ("disk_high", "disk", disk),
    ("backup_failed", "backup", backup),
]


@pytest.mark.parametrize(("kind", "subject", "arrange"), SCENARIOS, ids=[s[0] for s in SCENARIOS])
def test_running_three_times_keeps_exactly_one_open_alert(
    setup: Setup, kind: AlertKind, subject: str, arrange: Arrange
) -> None:
    extra = arrange(setup)

    for _ in range(3):
        setup.world.clock.advance(timedelta(minutes=30))
        setup.monitor(**extra)

    [alert] = setup.alerts(kind)
    assert (alert.subject, alert.status, alert.occurrences) == (subject, "open", 3)
    assert alert.first_seen_at < alert.last_seen_at


def test_the_result_lists_what_was_found(setup: Setup) -> None:
    setup.disk.percent = 95

    result = setup.monitor()

    assert {(c.kind, c.subject) for c in result.conditions} >= {
        ("disk_high", "disk"),
        ("data_stale", "data"),
        ("pipeline_missed", "2024-06-28"),
    }
    assert {alert.kind for alert in result.alerts} == {c.kind for c in result.conditions}


def test_a_message_names_the_numbers(setup: Setup) -> None:
    setup.disk.percent = 95

    setup.monitor()

    [alert] = setup.alerts("disk_high")
    assert "95" in alert.message
    assert "80" in alert.message


# --- tự đóng -----------------------------------------------------------------------------------


def closed(setup: Setup, kind: AlertKind) -> list[Alert]:
    return [a for a in setup.alerts(kind, everything=True) if a.status == "resolved"]


def test_disk_closes_by_itself_when_it_falls_below_the_limit(setup: Setup) -> None:
    setup.disk.percent = 95
    setup.monitor()
    setup.disk.percent = 70

    setup.monitor()

    [alert] = closed(setup, "disk_high")
    assert alert.resolution == "auto"
    assert setup.alerts("disk_high") == []


def test_stale_data_closes_by_itself_when_data_arrives(setup: Setup) -> None:
    setup.monitor()
    assert len(setup.alerts("data_stale")) == 1

    setup.world.ingest(FRIDAY)
    setup.monitor()

    [alert] = closed(setup, "data_stale")
    assert alert.resolution == "auto"


def test_a_backup_failure_closes_by_itself_after_a_newer_ok_row(setup: Setup) -> None:
    setup.add_run("backup", "failed", text="restic: lỗi giả")
    setup.monitor(backup_max_age_hours=36)
    assert len(setup.alerts("backup_failed")) == 1
    setup.add_run("backup", "ok")

    setup.monitor(backup_max_age_hours=36)

    [alert] = closed(setup, "backup_failed")
    assert alert.resolution == "auto"


def test_a_failed_session_closes_by_itself_after_a_newer_ok_row(setup: Setup) -> None:
    setup.add_run("daily", "failed", text="VNM: lỗi giả")
    setup.monitor()
    assert [a.subject for a in setup.alerts("pipeline_failed")] == ["2024-06-28"]
    setup.add_run("daily", "ok")

    setup.monitor()

    [alert] = closed(setup, "pipeline_failed")
    assert (alert.subject, alert.resolution) == ("2024-06-28", "auto")


def test_a_missed_session_is_never_closed_by_the_monitor(setup: Setup) -> None:
    setup.monitor()
    [alert] = setup.alerts("pipeline_missed")
    # Có lần chạy bù cho phiên đó: điều kiện “không có lần chạy nào” không còn đúng.
    setup.add_run("daily", "ok")

    setup.monitor()

    assert [a.alert_id for a in setup.alerts("pipeline_missed")] == [alert.alert_id]
    assert setup.alerts("pipeline_missed")[0].status == "open"


def test_a_missed_session_closes_only_by_acknowledging_it(setup: Setup) -> None:
    setup.monitor()
    [alert] = setup.alerts("pipeline_missed")
    assert alert.alert_id is not None

    setup.world.repository.acknowledge(alert.alert_id, at=setup.world.clock.now())
    setup.monitor()

    assert [a.resolution for a in closed(setup, "pipeline_missed")][0] == "ack"


# --- dòng nhật ký của chính bước monitor -------------------------------------------------------


# --- quality_blocked (FR-024) -------------------------------------------------------------------


def add_analyze(setup: Setup, symbol: str, status: RunStatus, text: str | None = None) -> None:
    setup.world.clock.advance(timedelta(minutes=1))
    now = setup.world.clock.now()
    setup.world.repository.save_run(
        RunRecord(
            run_id=str(uuid.uuid4()),
            step="analyze",
            symbol=symbol,
            target_session=FRIDAY,
            trigger="auto",
            status=status,
            started_at=now,
            finished_at=now,
            message=text,
        )
    )


def test_each_blocked_symbol_gets_exactly_one_quality_blocked_alert(setup: Setup) -> None:
    add_analyze(setup, "VCB", "blocked", "Q_OHLC_ORDER ngày 2024-06-18")
    add_analyze(setup, "SSI", "blocked", "Q_MISSING_DAY thiếu 3/20")
    add_analyze(setup, "MBB", "ok")

    for _ in range(3):
        setup.world.clock.advance(timedelta(minutes=30))
        setup.monitor()

    alerts = setup.alerts("quality_blocked")
    assert sorted((a.subject, a.occurrences) for a in alerts) == [("SSI", 3), ("VCB", 3)]
    [vcb] = [a for a in alerts if a.subject == "VCB"]
    assert "Q_OHLC_ORDER" in vcb.message


def test_a_quality_blocked_alert_closes_by_itself_when_the_symbol_is_no_longer_blocked(
    setup: Setup,
) -> None:
    add_analyze(setup, "VCB", "blocked", "Q_OHLC_ORDER ngày 2024-06-18")
    setup.monitor()
    assert [a.subject for a in setup.alerts("quality_blocked")] == ["VCB"]
    add_analyze(setup, "VCB", "ok")

    setup.monitor()

    assert setup.alerts("quality_blocked") == []
    [alert] = closed(setup, "quality_blocked")
    assert (alert.subject, alert.resolution) == ("VCB", "auto")


# --- reconcile_failed và source_fallback (FR-021, FR-023) ----------------------------------------


def add_reconciliation(setup: Setup, symbol: str, verdict: ReconcileVerdict) -> None:
    setup.world.clock.advance(timedelta(minutes=1))
    now = setup.world.clock.now()
    failing = verdict == "FAIL"
    setup.world.repository.save_results(
        str(uuid.uuid4()),
        [
            ReconcileResult(
                symbol=symbol,
                source_a="csv_cafef",
                source_b="backup",
                date_from=date(2024, 6, 3),
                date_to=FRIDAY,
                sessions=20,
                compared=20,
                only_a=0,
                only_b=0,
                close_mismatch=3 if failing else 0,
                volume_mismatch=0,
                missing_rate=0.0,
                mismatch_rate=0.15 if failing else 0.0,
                verdict=verdict,
                thresholds={"close_rel_tol": 0.005},
            )
        ],
        at=now,
    )


def test_each_failing_symbol_gets_exactly_one_reconcile_failed_alert(setup: Setup) -> None:
    add_reconciliation(setup, "VCB", "FAIL")
    add_reconciliation(setup, "SSI", "FAIL")
    add_reconciliation(setup, "MBB", "PASS")
    add_reconciliation(setup, "STB", "NO_DATA")

    for _ in range(3):
        setup.world.clock.advance(timedelta(minutes=30))
        setup.monitor()

    alerts = setup.alerts("reconcile_failed")
    assert sorted((a.subject, a.occurrences) for a in alerts) == [("SSI", 3), ("VCB", 3)]
    [vcb] = [a for a in alerts if a.subject == "VCB"]
    assert "csv_cafef" in vcb.message
    assert "backup" in vcb.message
    assert "3" in vcb.message


def test_a_reconcile_failed_alert_closes_when_the_latest_result_passes(setup: Setup) -> None:
    add_reconciliation(setup, "VCB", "FAIL")
    setup.monitor()
    assert [a.subject for a in setup.alerts("reconcile_failed")] == ["VCB"]
    add_reconciliation(setup, "VCB", "PASS")

    setup.monitor()

    assert setup.alerts("reconcile_failed") == []
    [alert] = closed(setup, "reconcile_failed")
    assert (alert.subject, alert.resolution) == ("VCB", "auto")


def add_raw_file(setup: Setup, source: str, day: date) -> None:
    setup.world.clock.advance(timedelta(minutes=1))
    count = len(setup.world.repository.load_raw_files())
    setup.world.repository.save_raw_file(
        RawFile(
            file_id=f"{source}:{day:%Y%m%d}",
            source=source,
            dataset="raw",
            file_date=day,
            sha256=f"{count:064x}",
            path=f"raw/{source}/{day:%Y%m%d}.zip",
            size_bytes=1,
            fetched_at=setup.world.clock.now(),
            origin="download",
        )
    )


def test_a_session_served_only_by_a_fallback_source_gets_one_source_fallback_alert(
    setup: Setup,
) -> None:
    add_raw_file(setup, "backup", FRIDAY)

    for _ in range(3):
        setup.world.clock.advance(timedelta(minutes=30))
        setup.monitor()

    [alert] = setup.alerts("source_fallback")
    assert (alert.subject, alert.occurrences) == (FRIDAY.isoformat(), 3)
    assert "backup" in alert.message
    assert "csv_cafef" in alert.message


def test_a_session_with_a_primary_file_has_no_source_fallback_alert(setup: Setup) -> None:
    add_raw_file(setup, "csv_cafef", FRIDAY)
    add_raw_file(setup, "backup", FRIDAY)  # nguồn phụ được lấy thêm để đối chiếu

    setup.monitor()

    assert setup.alerts("source_fallback") == []


def test_source_fallback_closes_when_a_new_session_comes_from_the_primary(setup: Setup) -> None:
    add_raw_file(setup, "backup", FRIDAY)
    setup.monitor()
    assert len(setup.alerts("source_fallback")) == 1
    add_raw_file(setup, "csv_cafef", MONDAY)

    setup.monitor()

    assert setup.alerts("source_fallback") == []
    [alert] = closed(setup, "source_fallback")
    assert alert.resolution == "auto"


def test_the_three_new_alert_kinds_close_by_themselves() -> None:
    from stock_analysis.pipeline.monitor import AUTO_CLOSE_KINDS

    assert {"quality_blocked", "source_fallback", "reconcile_failed"} <= set(AUTO_CLOSE_KINDS)


def test_the_monitor_writes_one_ok_row(setup: Setup) -> None:
    result = setup.monitor()

    [row] = setup.world.repository.list_runs(step="monitor")
    assert (row.status, row.symbol, row.run_id) == ("ok", "*", result.run_id)
    # Không có phiên đích: dòng của `monitor` không được làm phiên đang lỡ trông như đã chạy.
    assert row.target_session is None
    assert row.message is not None
    assert str(len(result.conditions)) in row.message


def test_a_failing_monitor_writes_a_failed_row_and_raises(setup: Setup) -> None:
    class Broken:
        def used_percent(self) -> float:
            raise OSError("không đọc được đĩa")

    with pytest.raises(OSError, match="không đọc được đĩa"):
        setup.monitor(disk=Broken())

    [row] = setup.world.repository.list_runs(step="monitor")
    assert row.status == "failed"
    assert "không đọc được đĩa" in (row.message or "")
    assert setup.alerts() == []


def test_a_failing_monitor_leaves_other_rows_alone(setup: Setup) -> None:
    setup.add_run("daily", "ok")

    class Broken:
        def used_percent(self) -> float:
            raise OSError("hỏng giả")

    with pytest.raises(OSError, match="hỏng giả"):
        setup.monitor(disk=Broken())

    assert [r.status for r in setup.world.repository.list_runs(step="daily")] == ["ok"]
