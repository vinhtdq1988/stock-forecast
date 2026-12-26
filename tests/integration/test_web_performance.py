"""Trang tải nhanh với nhiều năm dữ liệu: đếm truy vấn, không vẽ hình lúc xem, đo thời gian."""

import time
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import timedelta

import pytest

from stock_analysis.adapters.storage.sqlite.repository import SqliteRepository
from stock_analysis.core.calendar import TradingCalendar
from tests.helpers.pipeline_world import ROOT
from tests.helpers.report_world import HORIZONS, SESSION, forecast, symbols
from tests.helpers.web_world import WebWorld

pytestmark = pytest.mark.enable_socket

DAYS = 500
PAGES = (
    "/",
    "/symbols/MBB",
    "/performance",
    "/approvals",
    "/history?symbol=MBB",
    "/comparison",
    "/weights",
    "/reports",
    "/backtests",
)
MAX_SECONDS = 5.0
MAX_QUERIES = 150


class CountingWorld(WebWorld):
    """Đếm câu lệnh SQL mà các trang gửi đi."""

    queries = 0

    @contextmanager
    def open_repository(self) -> Iterator[SqliteRepository]:
        with super().open_repository() as repository:
            repository.connection.set_trace_callback(self._count)
            yield repository

    def _count(self, _statement: str) -> None:
        self.queries += 1


@pytest.fixture(scope="module")
def world(tmp_path_factory: pytest.TempPathFactory) -> CountingWorld:
    calendar = TradingCalendar.from_yaml(ROOT / "config" / "holidays_vn.yaml")
    days = calendar.trading_days(SESSION - timedelta(days=DAYS * 2), SESSION)[-DAYS:]
    found = CountingWorld(tmp_path_factory.mktemp("web"))
    found.seed(
        forecasts=[
            forecast(symbol, day, horizon, "UP")
            for day in days
            for symbol in symbols()
            for horizon in HORIZONS
        ],
        with_explanations=False,
    )
    return found


@pytest.mark.parametrize("path", PAGES)
def test_a_page_is_fast_and_asks_the_database_a_bounded_number_of_times(
    world: CountingWorld, path: str
) -> None:
    client = world.signed_in()
    client.get(path)  # lần đầu nạp template
    world.queries = 0

    started = time.perf_counter()
    answer = client.get(path)
    seconds = time.perf_counter() - started

    assert answer.status_code == 200
    assert seconds < MAX_SECONDS
    assert 0 < world.queries < MAX_QUERIES


def test_no_page_draws_a_figure(world: CountingWorld, monkeypatch: pytest.MonkeyPatch) -> None:
    from matplotlib.figure import Figure

    def refuse(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("dashboard không được vẽ hình lúc xem")

    monkeypatch.setattr(Figure, "savefig", refuse)
    client = world.signed_in()

    assert [client.get(path).status_code for path in PAGES] == [200] * len(PAGES)
