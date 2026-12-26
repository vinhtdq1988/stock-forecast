"""`sa run auto`: chọn phiên đích và việc cần làm theo lịch, đồng hồ và trạng thái đã lưu (R8)."""

import uuid
from collections.abc import Iterator, Sequence
from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import Any

import pytest

from stock_analysis.adapters.storage.run_lock import FileRunLock
from stock_analysis.config.loader import load_config
from stock_analysis.core import run_context
from stock_analysis.core.calendar import TradingCalendar
from stock_analysis.core.errors import LockedError
from stock_analysis.core.models import Instrument, RunRecord
from stock_analysis.pipeline.analyze import run_analyze
from stock_analysis.pipeline.auto import AutoResult, run_auto
from stock_analysis.pipeline.auto_decision import (
    Decision,
    SymbolFacts,
    decide,
    is_settled_skip,
    pending_symbols,
    session_deadline,
    target_session,
)
from stock_analysis.pipeline.session_state import SessionState
from stock_analysis.pipeline.steps import PostStep, StepContext, StepOutcome
from tests.helpers.analysis_world import app_context, check_and_adjust
from tests.helpers.clock import VIETNAM
from tests.helpers.pipeline_world import ROOT, SYMBOLS, create_world
from tests.helpers.scripted_source import with_source

CALENDAR = TradingCalendar.from_yaml(ROOT / "config" / "holidays_vn.yaml")
CONFIG = load_config(base_dir=ROOT, env={})
HORIZONS = ("h5", "h20")
FRIDAY, MONDAY = date(2024, 6, 28), date(2024, 7, 1)


def at(day: date, hour: int, minute: int = 0) -> datetime:
    return datetime.combine(day, time(hour, minute), VIETNAM)


# --- hàm thuần ---------------------------------------------------------------------------------


def done(symbol: str = "MBB", horizons: Sequence[str] = HORIZONS) -> SymbolFacts:
    return SymbolFacts(symbol, frozenset(horizons))


def target(now: datetime) -> date:
    return target_session(now, calendar=CALENDAR, first_run_time=time(21, 45), timezone=VIETNAM.key)


@pytest.mark.parametrize(
    ("now", "expected"),
    [
        (at(date(2024, 6, 27), 21, 44), date(2024, 6, 26)),  # chưa tới giờ: phiên trước
        (at(date(2024, 6, 27), 21, 45), date(2024, 6, 27)),
        (at(FRIDAY, 7), date(2024, 6, 27)),
        (at(date(2024, 6, 29), 12), FRIDAY),  # thứ Bảy vẫn là phiên thứ Sáu
        (at(date(2024, 6, 30), 23), FRIDAY),  # Chủ nhật cũng vậy
        (at(MONDAY, 8), FRIDAY),
        (at(date(2024, 4, 30), 22), date(2024, 4, 26)),  # nghỉ lễ không tạo phiên mới
    ],
)
def test_the_target_session_is_the_latest_one_past_its_run_time(
    now: datetime, expected: date
) -> None:
    assert target(now) == expected


def test_the_deadline_is_the_opening_of_the_next_session() -> None:
    deadline = session_deadline(FRIDAY, calendar=CALENDAR, open_time=time(9), timezone=VIETNAM.key)

    assert deadline == at(MONDAY, 9)


def decision(now: datetime, facts: Sequence[SymbolFacts]) -> Decision:
    return decide(
        now=now,
        calendar=CALENDAR,
        schedule=CONFIG.schedule,
        market=CONFIG.market_rules,
        horizons=HORIZONS,
        facts_of=lambda _day: facts,
    )


def test_nothing_to_do_when_the_session_is_done() -> None:
    result = decision(at(date(2024, 6, 29), 12), [done("MBB"), done("VNM")])

    assert (result.action, result.session) == ("exit", FRIDAY)
    assert "đã xong" in result.reason


def test_a_session_that_is_not_done_runs_for_the_pending_symbols_only() -> None:
    facts = [done("MBB"), SymbolFacts("VNM", frozenset({"h5"}))]

    result = decision(at(FRIDAY, 22), facts)

    assert (result.action, result.symbols) == ("run", ("VNM",))


@pytest.mark.parametrize(
    "now",
    [at(FRIDAY, 22), at(date(2024, 6, 29), 14), at(date(2024, 6, 30), 20), at(MONDAY, 7)],
)
def test_the_session_is_caught_up_until_the_next_one_opens(now: datetime) -> None:
    assert decision(now, [SymbolFacts("MBB", frozenset())]).action == "run"


def test_the_next_session_opening_makes_it_a_missed_session() -> None:
    result = decision(at(MONDAY, 9), [done("MBB"), SymbolFacts("VNM", frozenset())])

    assert (result.action, result.session, result.symbols) == ("missed", FRIDAY, ("VNM",))
    assert "VNM" in result.reason


def test_a_suspended_or_short_symbol_does_not_hold_the_session() -> None:
    facts = [done("MBB"), SymbolFacts("VNM", frozenset(), settled_skip=True)]

    assert pending_symbols(facts, HORIZONS) == ()
    assert decision(at(FRIDAY, 22), facts).action == "exit"


def test_a_missing_horizon_keeps_the_session_open() -> None:
    assert pending_symbols([done("MBB", ["h5"])], HORIZONS) == ("MBB",)


def sessions_until(day: date, count: int) -> list[date]:
    return [day - timedelta(days=i) for i in range(count)]


@pytest.mark.parametrize(
    ("suspended_from", "sessions", "expected"),
    [
        (None, 300, False),
        (date(2024, 6, 1), 300, True),
        (date(2024, 7, 1), 300, False),
        (None, 100, True),
    ],
)
def test_only_unchanging_reasons_settle_a_skip(
    suspended_from: date | None, sessions: int, expected: bool
) -> None:
    instrument = Instrument(
        symbol="MBB", exchange="HOSE", sector="bank", suspended_from=suspended_from
    )

    settled = is_settled_skip(
        instrument,
        sessions_until(FRIDAY, sessions),
        session=FRIDAY,
        min_history_sessions=250,
        history_start=date(2015, 1, 1),
    )

    assert settled is expected


def test_a_symbol_without_a_price_is_not_settled() -> None:
    instrument = Instrument(symbol="MBB", exchange="HOSE", sector="bank")

    assert not is_settled_skip(
        instrument,
        sessions_until(FRIDAY - timedelta(days=1), 300),
        session=FRIDAY,
        min_history_sessions=250,
        history_start=date(2015, 1, 1),
    )


# --- chạy thật trên dữ liệu mẫu ---------------------------------------------------------------


class Setup:
    def __init__(self, directory: Path) -> None:
        self.world, self.source = with_source(
            create_world(directory / "world"), directory / "files"
        )
        self.lock = FileRunLock(directory / "run.lock")

    def run(self, now: datetime, **changes: Any) -> AutoResult:
        self.world.clock.set(now)
        run_context.start_run()
        setup = app_context(self.world).analysis_setup()
        arguments: dict[str, Any] = {
            "source": self.source,
            "repository": self.world.repository,
            "sources": self.world.sources(),
            "calendar": self.world.calendar,
            "clock": self.world.clock,
            "lock": self.lock,
            "reports_dir": self.world.reports,
        }
        arguments["config"] = self.world.config
        return run_auto(lambda _session: setup, **{**arguments, **changes})

    def forecasts(self) -> list[Any]:
        return self.world.repository.load_forecasts()


@pytest.fixture
def auto(tmp_path: Path) -> Iterator[Setup]:
    found = Setup(tmp_path)
    yield found
    found.world.repository.close()


def test_before_the_run_time_with_the_session_done_it_exits_at_once(auto: Setup) -> None:
    auto.source.publish(FRIDAY)
    auto.run(at(FRIDAY, 22))
    fetches = len(auto.source.fetches)

    result = auto.run(at(date(2024, 6, 29), 10))

    assert (result.action, result.status) == ("exit", "ok")
    assert len(auto.source.fetches) == fetches
    assert len(auto.forecasts()) == 10


def test_the_source_without_a_file_is_waiting_then_picked_up_next_time(auto: Setup) -> None:
    waiting = auto.run(at(FRIDAY, 22))

    assert (waiting.action, waiting.status) == ("run", "ok")
    assert auto.forecasts() == []
    [row] = list(auto.world.repository.list_runs(step="daily"))
    assert (row.status, row.trigger, row.target_session) == ("waiting", "auto", FRIDAY)

    auto.source.publish(FRIDAY)
    later = auto.run(at(FRIDAY, 22, 30))

    assert later.status == "ok"
    assert len(auto.forecasts()) == 10
    assert all(f.live_eligible for f in auto.forecasts())


def test_a_file_published_at_noon_on_saturday_still_gives_live_forecasts(auto: Setup) -> None:
    assert auto.run(at(FRIDAY, 22)).status == "ok"
    auto.source.publish(FRIDAY)

    result = auto.run(at(date(2024, 6, 29), 14))

    assert (result.action, result.session) == ("run", FRIDAY)
    assert len(auto.forecasts()) == 10
    assert all(f.live_eligible for f in auto.forecasts())


def test_a_machine_that_was_off_at_21_45_still_makes_live_forecasts(auto: Setup) -> None:
    auto.source.publish(FRIDAY)

    result = auto.run(at(MONDAY, 7))

    assert (result.action, result.session) == ("run", FRIDAY)
    assert len(auto.forecasts()) == 10
    assert all(f.live_eligible for f in auto.forecasts())


def test_after_the_next_session_opens_the_miss_is_recorded_once_with_a_reason(
    auto: Setup,
) -> None:
    auto.run(at(FRIDAY, 22))

    first = auto.run(at(MONDAY, 9, 30))
    again = auto.run(at(MONDAY, 10))

    assert (first.action, first.status) == ("missed", "failed")
    assert again.action == "missed"
    assert again.status == "ok"
    rows = [
        r for r in auto.world.repository.list_runs(step="daily") if "Bị lỡ" in (r.message or "")
    ]
    assert [(r.status, r.target_session) for r in rows] == [("failed", FRIDAY)]
    assert auto.forecasts() == []


def test_a_failing_evaluation_neither_fails_the_session_nor_asks_for_a_rerun(
    auto: Setup, monkeypatch: pytest.MonkeyPatch
) -> None:
    auto.source.publish(FRIDAY)

    def broken(*args: Any, **kwargs: Any) -> None:
        raise RuntimeError("chấm điểm hỏng giả")

    monkeypatch.setattr("stock_analysis.pipeline.daily.run_evaluate", broken)

    first = auto.run(at(FRIDAY, 22))
    fetches = len(auto.source.fetches)
    again = auto.run(at(date(2024, 6, 29), 10))

    assert first.daily is not None
    assert (first.status, first.daily.status) == ("ok", "ok")
    assert first.daily.evaluation_error is not None
    assert len(auto.forecasts()) == 10
    assert (again.action, again.status) == ("exit", "ok")
    assert len(auto.source.fetches) == fetches


def test_a_holiday_makes_no_new_session_and_exits_when_the_last_one_is_done(auto: Setup) -> None:
    auto.source.publish(FRIDAY)
    auto.run(at(FRIDAY, 22))

    result = auto.run(at(date(2024, 6, 30), 23))

    assert (result.action, result.session) == ("exit", FRIDAY)


def test_a_symbol_without_a_price_is_redone_alone_when_the_file_changes(auto: Setup) -> None:
    auto.source.publish(FRIDAY, missing=[("VNM", FRIDAY)])
    first = auto.run(at(FRIDAY, 22))

    assert first.daily is not None
    assert first.daily.status == "partial"
    assert len(auto.forecasts()) == 8
    done_ids = {f.forecast_id for f in auto.forecasts()}

    auto.source.publish(FRIDAY)
    second = auto.run(at(FRIDAY, 22, 30))

    assert second.status == "ok"
    saved = auto.forecasts()
    assert done_ids <= {f.forecast_id for f in saved}
    assert [f.symbol for f in saved if f.forecast_id not in done_ids] == ["VNM", "VNM"]
    assert auto.run(at(FRIDAY, 23)).action == "exit"


def test_a_suspended_symbol_does_not_keep_the_session_open(auto: Setup) -> None:
    symbols = list(auto.world.config.universe.symbols)
    symbols[0] = symbols[0].model_copy(update={"suspended_from": date(2024, 6, 1)})
    universe = auto.world.config.universe.model_copy(update={"symbols": tuple(symbols)})
    auto.world.config = auto.world.config.model_copy(update={"universe": universe})
    auto.source.publish(FRIDAY)

    first = auto.run(at(FRIDAY, 22))
    second = auto.run(at(FRIDAY, 22, 30))

    assert first.status == "ok"
    assert second.action == "exit"
    assert {f.symbol for f in auto.forecasts()} == set(SYMBOLS) - {"MBB"}


def test_forecasts_of_other_analyzers_do_not_count_as_done(auto: Setup) -> None:
    auto.world.ingest()
    check_and_adjust(auto.world)
    auto.world.clock.set(at(FRIDAY, 22))
    run_context.start_run()
    # Phân tích bằng một phương pháp cho phiên bản mô hình khác với cấu hình chính.
    run_analyze(
        app_context(auto.world).analysis_setup(["trend"]),
        repository=auto.world.repository,
        calendar=auto.world.calendar,
        clock=auto.world.clock,
        manual=auto.world.sources().manual,
        as_of=FRIDAY,
    )
    assert len(auto.forecasts()) == 10

    result = auto.run(at(FRIDAY, 23))

    assert (result.action, result.symbols) == ("run", tuple(SYMBOLS))


def test_failed_post_step_rows_do_not_change_what_auto_decides(auto: Setup) -> None:
    auto.source.publish(FRIDAY)
    first = auto.run(at(FRIDAY, 22))
    assert first.daily is not None
    now = at(FRIDAY, 22, 15)
    for step in ("monitor", "learn", "report"):
        auto.world.repository.save_run(
            RunRecord(
                run_id=first.daily.run_id,
                step=step,
                target_session=FRIDAY,
                trigger="auto",
                status="failed",
                started_at=now,
                finished_at=now,
                message="bước phụ hỏng giả",
            )
        )
    fetches = len(auto.source.fetches)

    again = auto.run(at(date(2024, 6, 29), 10))

    assert (again.action, again.status) == ("exit", "ok")
    assert len(auto.source.fetches) == fetches
    assert len(auto.forecasts()) == 10


def test_the_status_of_auto_follows_the_forecasts_only(auto: Setup) -> None:
    auto.source.publish(FRIDAY)

    result = auto.run(at(FRIDAY, 22))

    assert result.daily is not None
    assert result.status == result.daily.status == "ok"


def test_the_post_steps_reach_run_daily_so_monitor_and_report_run_on_the_server(
    auto: Setup,
) -> None:
    auto.source.publish(FRIDAY)
    calls: list[StepContext] = []

    def step(name: str) -> PostStep:
        def run(context: StepContext) -> StepOutcome:
            calls.append(context)
            return StepOutcome(f"{name} xong")

        return PostStep(name, run)

    result = auto.run(at(FRIDAY, 22), post_steps=[step("report"), step("monitor")])

    assert result.daily is not None
    # Thứ tự chuẩn: monitor rồi report, bất kể thứ tự truyền vào.
    assert [(s.name, s.status) for s in result.daily.post_steps] == [
        ("monitor", "ok"),
        ("report", "ok"),
    ]
    assert [context.session for context in calls] == [FRIDAY, FRIDAY]
    assert {context.trigger for context in calls} == {"auto"}
    rows = {
        row.step: row
        for step_name in ("monitor", "report")
        for row in auto.world.repository.list_runs(step=step_name)
    }
    assert {name: (row.status, row.trigger) for name, row in rows.items()} == {
        "monitor": ("ok", "auto"),
        "report": ("ok", "auto"),
    }


def test_without_post_steps_nothing_extra_runs(auto: Setup) -> None:
    auto.source.publish(FRIDAY)

    result = auto.run(at(FRIDAY, 22))

    assert result.daily is not None
    assert result.daily.post_steps == []
    assert list(auto.world.repository.list_runs(step="report")) == []


def analyze_row(symbol: str, status: str, session: date, started: datetime) -> RunRecord:
    return RunRecord.model_validate(
        {
            "run_id": str(uuid.uuid4()),
            "step": "analyze",
            "symbol": symbol,
            "target_session": session,
            "trigger": "auto",
            "status": status,
            "started_at": started,
            "finished_at": started,
            "message": "thử nghiệm",
        }
    )


def settled(auto: Setup, session: date) -> dict[str, bool]:
    state = SessionState(auto.world.repository, auto.world.config)
    return {fact.symbol: fact.settled_skip for fact in state.facts(session, "spec")}


def test_a_symbol_blocked_by_the_quality_gate_counts_as_settled_for_the_session(
    auto: Setup,
) -> None:
    repository = auto.world.repository
    repository.save_run(analyze_row("VNM", "blocked", FRIDAY, at(FRIDAY, 22)))

    found = settled(auto, FRIDAY)

    assert found["VNM"] is True
    assert not any(value for symbol, value in found.items() if symbol != "VNM")


def test_a_blocked_row_of_another_session_or_an_older_row_does_not_settle(auto: Setup) -> None:
    repository = auto.world.repository
    repository.save_run(analyze_row("VNM", "blocked", date(2024, 6, 27), at(FRIDAY, 22)))
    repository.save_run(analyze_row("VCB", "blocked", FRIDAY, at(FRIDAY, 22)))
    repository.save_run(analyze_row("VCB", "ok", FRIDAY, at(FRIDAY, 23)))

    found = settled(auto, FRIDAY)

    assert found["VNM"] is False
    assert found["VCB"] is False


def test_a_second_run_at_the_same_time_is_refused(auto: Setup) -> None:
    with auto.lock.hold(), pytest.raises(LockedError):
        auto.run(at(FRIDAY, 22))
