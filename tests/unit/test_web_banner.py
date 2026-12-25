"""Banner sức khỏe của dashboard, tính lúc xem (FR-016): đồng hồ chạy tiếp thì banner vẫn thấy dữ
liệu cũ dù không tiến trình nào ghi gì."""

from collections.abc import Iterator
from datetime import date, datetime, time, timedelta
from pathlib import Path

import pandas as pd
import pytest

from stock_analysis.adapters.storage.sqlite.repository import SqliteRepository
from stock_analysis.core.calendar import TradingCalendar
from stock_analysis.core.learned import SafeModeEvent
from stock_analysis.core.models import ALL_SYMBOLS, Forecast
from stock_analysis.pipeline.safe_mode import resume
from stock_analysis.pipeline.session_state import daily_message
from stock_analysis.web.banner import Banner, build_banner
from tests.helpers.bars import rising
from tests.helpers.clock import VIETNAM, FakeClock
from tests.helpers.learned import event, state
from tests.helpers.pipeline_world import ROOT
from tests.helpers.report_world import (
    HORIZONS,
    SESSION,
    SPEC,
    config,
    forecast,
    open_repository,
    run_row,
    store,
    symbols,
)

CALENDAR = TradingCalendar.from_yaml(ROOT / "config" / "holidays_vn.yaml")
BARS = rising(1400).reset_index()
# Thứ Sáu 26/04/2024 là phiên cuối trước kỳ nghỉ 29/04–01/05.
BEFORE_HOLIDAY = date(2024, 4, 26)


def at(day: date, hour: int, minute: int = 0) -> datetime:
    return datetime.combine(day, time(hour, minute), VIETNAM)


def done(session: date) -> list[Forecast]:
    return [
        forecast(symbol, session, horizon, "UP") for symbol in symbols() for horizon in HORIZONS
    ]


class World:
    """Kho có dự báo đủ của một phiên và giá đến đúng phiên đó; mọi thứ sau đó là im lặng."""

    def __init__(self, directory: Path, session: date, monkeypatch: pytest.MonkeyPatch) -> None:
        self.repository: SqliteRepository = open_repository(directory)
        store(self.repository, done(session))
        self.repository.save_run(
            run_row("daily", ALL_SYMBOLS, "ok", daily_message(SPEC)).model_copy(
                update={"target_session": session}
            )
        )
        frame = BARS[BARS["date"] <= pd.Timestamp(session)]
        monkeypatch.setattr(self.repository, "load_bars", lambda symbol: frame)
        self.clock = FakeClock(at(session, 22))

    def banner(self, *, learning: bool = True) -> Banner:
        settings = config()
        changed = settings.learning.model_copy(update={"enabled": learning})
        return build_banner(
            repository=self.repository,
            config=settings.model_copy(update={"learning": changed}),
            calendar=CALENDAR,
            clock=self.clock,
            current_version=SPEC,
        )

    def stored_rows(self) -> int:
        return len(self.repository.list_runs()) + len(self.repository.list_alerts())


@pytest.fixture
def world(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[World]:
    found = World(tmp_path / "db", SESSION, monkeypatch)
    yield found
    found.repository.close()


def test_a_fresh_pipeline_gives_a_healthy_banner(world: World) -> None:
    banner = world.banner()

    assert (banner.latest_data, banner.expected_session) == (SESSION, SESSION)
    assert banner.sessions_behind == 0
    assert banner.missed == ()
    assert banner.healthy


def test_data_one_session_behind_is_within_the_threshold(world: World) -> None:
    world.clock.set(at(date(2024, 7, 1), 22))  # thứ Hai, dữ liệu mới nhất là thứ Sáu 28/06

    banner = world.banner()

    assert banner.sessions_behind == 1
    assert not banner.stale


def test_a_dead_pipeline_is_seen_as_stale_while_nothing_new_is_written(world: World) -> None:
    before = world.stored_rows()
    # Hai ngày làm việc trôi qua mà không tiến trình nào ghi gì.
    world.clock.set(at(date(2024, 7, 3), 10))

    banner = world.banner()

    assert banner.alerts == ()  # chưa có cảnh báo nào được lưu
    assert banner.latest_data == SESSION
    assert banner.expected_session == date(2024, 7, 2)
    assert banner.sessions_behind == 2
    assert banner.stale
    assert not banner.healthy
    assert world.stored_rows() == before  # banner chỉ đọc


def test_the_banner_follows_the_clock_each_time_it_is_built(world: World) -> None:
    assert not world.banner().stale

    world.clock.advance(timedelta(days=5))

    assert world.banner().stale


def test_no_prices_at_all_is_stale(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    empty = World(tmp_path / "empty", SESSION, monkeypatch)
    try:
        monkeypatch.setattr(empty.repository, "load_bars", lambda symbol: BARS.iloc[0:0])

        banner = empty.banner()

        assert banner.latest_data is None
        assert banner.stale
    finally:
        empty.repository.close()


# --- phiên bị lỡ -----------------------------------------------------------------------------


def test_three_missed_sessions_are_named_without_weekends_or_holidays(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    found = World(tmp_path / "holiday", BEFORE_HOLIDAY, monkeypatch)
    try:
        # Kỳ nghỉ 29/04–01/05 và hai cuối tuần nằm giữa; các phiên 02/05, 03/05 và 06/05 đều bị
        # lỡ khi đã sang sáng thứ Ba 07/05.
        found.clock.set(at(date(2024, 5, 7), 10))

        banner = found.banner()

        assert banner.missed == (date(2024, 5, 2), date(2024, 5, 3), date(2024, 5, 6))
        assert not any(not CALENDAR.is_trading_day(day) for day in banner.missed)
        assert banner.sessions_behind == 3
        assert banner.stale
    finally:
        found.repository.close()


def test_a_session_still_before_its_deadline_is_not_missed_yet(world: World) -> None:
    world.clock.set(at(date(2024, 7, 1), 22))  # phiên 01/07 đang chờ tới 9h sáng 02/07

    assert world.banner().missed == ()


def test_the_missed_sessions_start_after_the_last_complete_one(world: World) -> None:
    world.clock.set(at(date(2024, 7, 3), 10))

    banner = world.banner()

    assert SESSION not in banner.missed
    assert banner.missed == (date(2024, 7, 1), date(2024, 7, 2))


# --- cảnh báo và mục chờ duyệt ---------------------------------------------------------------


def test_open_alerts_are_listed_and_closed_ones_are_not(world: World) -> None:
    now = world.clock.now()
    world.repository.raise_alert("disk_high", "disk", "Đĩa đầy 91%", at=now)
    closed = world.repository.raise_alert("backup_failed", "backup", "Sao lưu lỗi", at=now)
    world.repository.acknowledge(closed.alert_id or 0, at=now)

    banner = world.banner()

    assert [(alert.kind, alert.subject) for alert in banner.alerts] == [("disk_high", "disk")]
    assert not banner.healthy


def test_the_pending_approval_count_comes_from_the_repository(world: World) -> None:
    assert world.banner().pending_approvals == 0

    for name in ("used", "waiting"):
        world.repository.save_learned_state(
            state(name, model_spec_version=SPEC), [event(name, "created", 0)]
        )
    world.repository.save_state_events([event("used", "approved", 1)])

    assert world.banner().pending_approvals == 1
    assert world.banner(learning=False).pending_approvals == 0


def enter_safe_mode(world: World) -> None:
    world.repository.save_safe_mode_event(
        SafeModeEvent(
            kind="enter",
            actor="system",
            reason="nguồn sửa giá",
            effective_from=date(2024, 7, 1),
            at=world.clock.now(),
        )
    )


def test_an_open_safe_mode_is_unhealthy_even_before_the_monitor_step_raises_its_alert(
    world: World,
) -> None:
    enter_safe_mode(world)

    banner = world.banner()

    assert banner.safe_mode is not None
    assert banner.safe_mode.reason == "nguồn sửa giá"
    assert not banner.healthy
    [alert] = banner.alerts
    assert alert.kind == "safe_mode"
    assert "sa monitor resume" in alert.message
    assert world.banner(learning=False).healthy  # tự học tắt thì safe mode không có tác dụng


def test_the_safe_mode_alert_is_not_shown_twice_and_leaving_it_is_healthy_again(
    world: World,
) -> None:
    enter_safe_mode(world)
    now = world.clock.now()
    world.repository.raise_alert("safe_mode", "safe_mode", "Đang ở safe mode", at=now)

    assert [alert.kind for alert in world.banner().alerts] == ["safe_mode"]

    resume(world.repository, actor="vinh", reason="đã xem", now=now)
    world.repository.resolve_alerts("safe_mode", None, at=now)
    assert world.banner().safe_mode is None
    assert world.banner().healthy
