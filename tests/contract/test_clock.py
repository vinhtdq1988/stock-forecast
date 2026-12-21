"""Contract test cho port `Clock`, chạy trên đồng hồ thật và đồng hồ giả."""

from collections.abc import Callable
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from stock_analysis.adapters.system_clock import SystemClock
from stock_analysis.core.ports import Clock
from tests.helpers.clock import FakeClock

VIETNAM = "Asia/Ho_Chi_Minh"

FACTORIES: dict[str, Callable[[str], Clock]] = {
    "system": SystemClock,
    "fake": lambda zone: FakeClock(datetime(2024, 6, 28, 22), ZoneInfo(zone)),  # noqa: DTZ001 - đồng hồ giả, múi giờ do test gắn
}


@pytest.fixture(params=sorted(FACTORIES))
def factory(request: pytest.FixtureRequest) -> Callable[[str], Clock]:
    return FACTORIES[request.param]


@pytest.mark.parametrize(("zone", "offset"), [(VIETNAM, 7), ("UTC", 0)])
def test_time_carries_the_configured_timezone(
    factory: Callable[[str], Clock], zone: str, offset: int
) -> None:
    now = factory(zone).now()

    assert now.utcoffset() == timedelta(hours=offset)
    assert str(now.tzinfo) == zone


def test_time_never_goes_backwards_between_two_reads(factory: Callable[[str], Clock]) -> None:
    clock = factory(VIETNAM)

    assert clock.now() <= clock.now()
