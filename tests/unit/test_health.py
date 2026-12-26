"""`sa health`: trạng thái từng phiên suy ra từ lịch giao dịch và dữ liệu đã lưu."""

from collections.abc import Sequence
from datetime import date, datetime, time
from typing import Any

from stock_analysis.cli.commands.health import fill_health
from stock_analysis.cli.output import CommandResult
from stock_analysis.core.calendar import TradingCalendar
from stock_analysis.core.models import RunRecord, RunStatus
from stock_analysis.pipeline.auto_decision import SymbolFacts
from stock_analysis.pipeline.health import HealthReport, SessionHealth, build_health
from stock_analysis.pipeline.session_state import daily_message
from stock_analysis.pipeline.success_rate import SuccessRate
from tests.helpers.clock import VIETNAM
from tests.helpers.pipeline_world import ROOT

CALENDAR = TradingCalendar.from_yaml(ROOT / "config" / "holidays_vn.yaml")
HORIZONS = ("h5", "h20")
THURSDAY, FRIDAY, MONDAY, TUESDAY = (
    date(2024, 6, 27),
    date(2024, 6, 28),
    date(2024, 7, 1),
    date(2024, 7, 2),
)
SYMBOLS = ("MBB", "VNM")
OLD, NEW = "a" * 12, "b" * 12


def at(day: date, hour: int, minute: int = 0) -> datetime:
    return datetime.combine(day, time(hour, minute), VIETNAM)


def run(
    step: str,
    symbol: str,
    session: date | None,
    status: RunStatus = "ok",
    message: str | None = None,
    when: datetime | None = None,
) -> RunRecord:
    started = when or at(session or THURSDAY, 22)
    return RunRecord(
        run_id="00000000-0000-4000-8000-000000000001",
        step=step,
        symbol=symbol,
        target_session=session,
        trigger="auto",
        status=status,
        started_at=started,
        finished_at=started,
        message=message,
    )


def daily(session: date, status: RunStatus = "ok", version: str = OLD, text: str = "") -> RunRecord:
    return run("daily", "*", session, status, daily_message(version, text))


def facts(complete: Sequence[str], version: str = OLD) -> Sequence[SymbolFacts]:
    return [SymbolFacts(s, frozenset(HORIZONS) if s in complete else frozenset()) for s in SYMBOLS]


def health(
    now: datetime,
    runs: Sequence[RunRecord],
    complete: dict[tuple[date, str], Sequence[str]] | None = None,
    **changes: Any,
) -> HealthReport:
    complete = complete or {}
    seen: list[tuple[date, str]] = []

    def facts_of(session: date, version: str) -> Sequence[SymbolFacts]:
        seen.append((session, version))
        return facts(complete.get((session, version), ()))

    arguments: dict[str, Any] = {
        "now": now,
        "calendar": CALENDAR,
        "first_run_time": time(21, 45),
        "open_time": time(9),
        "timezone": VIETNAM.key,
        "horizons": HORIZONS,
        "runs": runs,
        "facts_of": facts_of,
        "current_version": NEW,
        "start": THURSDAY,
        "latest_data": THURSDAY,
        "raw_bytes": 123,
    }
    return build_health(**{**arguments, **changes})


def of(report: HealthReport, day: date) -> SessionHealth:
    [found] = [item for item in report.sessions if item.session == day]
    return found


def test_the_four_states_of_a_session() -> None:
    runs = [daily(THURSDAY), daily(FRIDAY, "failed", text="lỗi nguồn")]
    complete = {(THURSDAY, OLD): SYMBOLS, (FRIDAY, OLD): ["MBB"]}

    before = health(at(MONDAY, 8), runs, complete)
    after = health(at(MONDAY, 9, 30), runs, complete)

    assert of(before, THURSDAY).status == "complete"
    # Thứ Sáu thiếu VNM; trước 09:00 sáng thứ Hai vẫn còn cơ hội bù.
    assert of(before, FRIDAY).status == "waiting"
    assert of(after, FRIDAY).status == "partial"
    assert of(after, FRIDAY).missing == {"VNM": "lỗi nguồn"}
    assert of(health(at(MONDAY, 10), runs), FRIDAY).status == "failed"


def test_a_session_with_no_symbol_done_after_the_deadline_failed() -> None:
    report = health(at(MONDAY, 10), [daily(FRIDAY, "failed", text="nguồn lỗi")])

    friday = of(report, FRIDAY)
    assert (friday.status, friday.missed) == ("failed", False)
    assert friday.missing["MBB"] == "nguồn lỗi"


def test_a_session_with_no_row_at_all_is_missed() -> None:
    report = health(at(MONDAY, 10), [], start=FRIDAY)

    friday = of(report, FRIDAY)
    assert (friday.status, friday.missed) == ("failed", True)
    assert all("Không có lần chạy nào" in reason for reason in friday.missing.values())
    assert report.problems == [friday]


def test_the_missed_record_of_auto_keeps_the_session_missed() -> None:
    reason = "Bị lỡ phiên 2024-06-28: phiên kế tiếp đã mở cửa"
    report = health(at(MONDAY, 10), [daily(FRIDAY, "failed", text=reason)], start=FRIDAY)

    friday = of(report, FRIDAY)
    assert (friday.status, friday.missed) == ("failed", True)
    assert friday.missing["MBB"] == reason


def test_a_missed_session_is_waiting_before_the_deadline() -> None:
    report = health(at(MONDAY, 8), [], start=FRIDAY)

    assert of(report, FRIDAY).status == "waiting"
    assert report.problems == []


def test_the_reason_of_each_missing_forecast_comes_from_its_analysis_row() -> None:
    runs = [
        daily(FRIDAY, "failed"),
        run("analyze", "VNM", FRIDAY, "skipped", "Mã không có giá tại ngày 2024-06-28"),
        run("analyze", "MBB", FRIDAY, "failed", "RuntimeError: hỏng"),
    ]

    report = health(at(MONDAY, 10), runs, start=FRIDAY)

    assert of(report, FRIDAY).missing == {
        "MBB": "RuntimeError: hỏng",
        "VNM": "Mã không có giá tại ngày 2024-06-28",
    }


def test_weekends_and_holidays_are_not_sessions() -> None:
    report = health(at(date(2024, 7, 1), 10), [], start=date(2024, 6, 28))

    assert [item.session for item in report.sessions] == [FRIDAY]


def test_a_session_counts_only_after_its_run_time() -> None:
    report = health(at(FRIDAY, 21, 44), [], start=THURSDAY)

    assert [item.session for item in report.sessions] == [THURSDAY]


def test_the_version_of_the_run_decides_not_the_current_configuration() -> None:
    runs = [daily(FRIDAY, version=OLD)]
    # Thứ Sáu đủ dự báo của phiên bản cũ; cấu hình hôm nay là phiên bản mới.
    report = health(at(MONDAY, 10), runs, {(FRIDAY, OLD): SYMBOLS}, start=FRIDAY)

    assert of(report, FRIDAY).status == "complete"
    assert of(report, FRIDAY).model_spec_version == OLD


def test_without_a_run_the_current_version_is_used() -> None:
    report = health(at(MONDAY, 10), [], {(FRIDAY, NEW): SYMBOLS}, start=FRIDAY)

    assert of(report, FRIDAY).status == "complete"


def test_the_latest_run_of_a_session_gives_the_version() -> None:
    runs = [daily(FRIDAY, "failed", OLD), daily(FRIDAY, "ok", NEW)]
    runs[1] = runs[1].model_copy(update={"started_at": at(FRIDAY, 23)})

    report = health(at(MONDAY, 10), runs, {(FRIDAY, NEW): SYMBOLS}, start=FRIDAY)

    assert of(report, FRIDAY).model_spec_version == NEW
    assert of(report, FRIDAY).status == "complete"


def test_a_symbol_settled_by_an_unchanging_skip_is_complete() -> None:
    def facts_of(session: date, version: str) -> Sequence[SymbolFacts]:
        return [
            SymbolFacts("MBB", frozenset(HORIZONS)),
            SymbolFacts("VNM", frozenset(), settled_skip=True),
        ]

    report = build_health(
        now=at(MONDAY, 10),
        calendar=CALENDAR,
        first_run_time=time(21, 45),
        open_time=time(9),
        timezone=VIETNAM.key,
        horizons=HORIZONS,
        runs=[],
        facts_of=facts_of,
        current_version=NEW,
        start=FRIDAY,
        latest_data=FRIDAY,
        raw_bytes=0,
    )

    assert of(report, FRIDAY).status == "complete"


def test_the_summary_has_the_last_run_the_latest_data_and_the_size() -> None:
    runs = [daily(THURSDAY), daily(FRIDAY, "failed", text="lỗi")]

    report = health(at(MONDAY, 10), runs, latest_data=THURSDAY, raw_bytes=4096)

    assert report.last_run == runs[1]
    assert (report.latest_data, report.raw_bytes) == (THURSDAY, 4096)


def test_without_a_start_there_is_nothing_to_list() -> None:
    report = health(at(MONDAY, 10), [], start=None)

    assert report.sessions == []
    assert report.start is None


def test_the_success_rate_splits_first_tries_retries_and_failures() -> None:
    retried = [
        daily(FRIDAY, "failed", text="lỗi nguồn").model_copy(
            update={"started_at": at(FRIDAY, 21, 50)}
        ),
        daily(FRIDAY).model_copy(update={"started_at": at(FRIDAY, 23)}),
    ]
    complete: dict[tuple[date, str], Sequence[str]] = {
        (THURSDAY, OLD): SYMBOLS,
        (FRIDAY, OLD): SYMBOLS,
    }

    # 10 giờ thứ Ba: thứ Hai đã quá hạn và bị lỡ, thứ Bảy và Chủ nhật không phải phiên.
    report = health(at(TUESDAY, 10), [daily(THURSDAY), *retried], complete)

    assert report.success == SuccessRate(first_try=1, after_retry=1, failed=1)


def test_a_session_that_can_still_be_run_is_not_counted_yet() -> None:
    report = health(at(MONDAY, 8), [], start=FRIDAY)

    assert of(report, FRIDAY).status == "waiting"
    assert report.success.rate is None


def test_the_command_shows_the_rate_in_text_and_json() -> None:
    report = health(at(MONDAY, 10), [daily(THURSDAY)], {(THURSDAY, OLD): SYMBOLS})
    result = CommandResult("run-1")

    fill_health(result, report)

    assert result.items[0]["success"] == {
        "sessions": 2,
        "first_try": 1,
        "after_retry": 0,
        "failed": 1,
        "rate": 0.5,
    }
    [line] = [line for line in result.lines if "thành công" in line]
    assert "1/2" in line
    assert "50" in line


def test_the_command_says_so_when_no_session_can_be_counted() -> None:
    result = CommandResult("run-1")

    fill_health(result, health(at(MONDAY, 10), [], start=None))

    assert result.items[0]["success"]["rate"] is None
    assert any("chưa có phiên nào" in line for line in result.lines)


def test_missing_and_failed_sessions_are_the_problems() -> None:
    runs = [daily(THURSDAY), daily(FRIDAY, "failed", text="lỗi")]

    report = health(at(TUESDAY, 10), runs, {(THURSDAY, OLD): SYMBOLS}, start=THURSDAY)

    assert [item.session for item in report.problems] == [FRIDAY, MONDAY]
