"""Trang so champion với challenger (spec 003, US5, tiêu chí 2)."""

from collections.abc import Iterator
from datetime import date
from pathlib import Path

import pytest

from stock_analysis.adapters.storage.sqlite.repository import SqliteRepository
from stock_analysis.backtest.comparison import ShadowComparison
from stock_analysis.core.calendar import TradingCalendar
from stock_analysis.pipeline.promotion import assess
from stock_analysis.reporting.disclaimer import ENGLISH, VIETNAMESE
from stock_analysis.web.comparison import ComparisonView, comparison_payload, comparison_view
from tests.helpers.challenger_world import fill, sessions
from tests.helpers.clock import FakeClock
from tests.helpers.pipeline_world import ROOT
from tests.helpers.promotion_world import THRESHOLDS, fill_ready
from tests.helpers.report_world import GENERATED_AT, SESSION, config, open_repository
from tests.unit.test_promotion import ML_OVERLAY, save_state

CHAMPION, SPEC = "specCHAMPION", "specUNGVIEN1"
CALENDAR = TradingCalendar.from_yaml(ROOT / "config" / "holidays_vn.yaml")


@pytest.fixture
def repository(tmp_path: Path) -> Iterator[SqliteRepository]:
    found = open_repository(tmp_path)
    yield found
    found.close()


def view_of(repository: SqliteRepository, champion: str = CHAMPION) -> ComparisonView:
    return comparison_view(
        repository=repository,
        config=config(),
        calendar=CALENDAR,
        clock=FakeClock(GENERATED_AT),
        champion_spec=champion,
    )


def gate_sessions(repository: SqliteRepository) -> dict[str, int]:
    """Số phiên shadow mà cổng promotion đếm."""
    found = assess(
        repository,
        SPEC,
        champion_spec=CHAMPION,
        computed_spec=SPEC,
        config=config(),
        session=SESSION,
        confirm=False,
        note="",
    )
    values = found.conditions[1].values["horizons"]
    return {name: item["sessions"] for name, item in values.items()}


def test_the_difference_the_interval_and_the_sessions_are_shown(
    repository: SqliteRepository,
) -> None:
    fill_ready(repository, champion=CHAMPION, spec=SPEC)

    [item] = view_of(repository).items

    assert (item.model_spec_version, item.experiment_id) == (SPEC, "ung-vien")
    assert (item.after, item.min_sessions) == (date(2024, 3, 1), 20)
    h5 = item.horizons["h5"]
    # Challenger luôn đúng (Brier 0,24). Champion đúng 1/3 số lần: chênh lệch gần 2/3 × 0,72.
    assert h5.improvement == pytest.approx(0.48, abs=0.05)
    assert h5.ci is not None
    assert h5.improvement is not None
    assert h5.ci[0] < h5.improvement < h5.ci[1]
    assert h5.enough
    assert item.long_horizons == ("h20",)


def test_the_sessions_are_those_the_promotion_gate_counts(repository: SqliteRepository) -> None:
    fill_ready(repository, champion=CHAMPION, spec=SPEC, skip=frozenset(sessions()[:10]))

    [item] = view_of(repository).items

    shown = {name: found.sessions for name, found in item.horizons.items()}
    assert shown == gate_sessions(repository)
    assert shown["h5"] == len(sessions()) - 15


def test_sessions_before_the_first_approved_model_are_not_counted(
    repository: SqliteRepository,
) -> None:
    days = sessions()
    fill_ready(
        repository,
        champion=CHAMPION,
        spec=SPEC,
        overlay=ML_OVERLAY,
        learned=dict.fromkeys(days[15:], "co-mo-hinh"),
    )
    save_state(repository, "co-mo-hinh", with_model=True)

    [item] = view_of(repository).items

    shown = {name: found.sessions for name, found in item.horizons.items()}
    assert item.learned
    assert shown == gate_sessions(repository)
    assert shown["h5"] == len(days) - 15 - 5


def test_too_few_sessions_are_flagged(repository: SqliteRepository) -> None:
    fill_ready(
        repository,
        champion=CHAMPION,
        spec=SPEC,
        thresholds=THRESHOLDS | {"champion_challenger.min_shadow_sessions": 60},
    )

    [item] = view_of(repository).items

    assert not any(found.enough for found in item.horizons.values())


def test_a_challenger_that_cannot_be_compared_still_has_an_entry(
    repository: SqliteRepository,
) -> None:
    fill(repository, with_challenger=True)  # thí nghiệm này không đăng ký ngưỡng

    [item] = view_of(repository).items

    assert item == ShadowComparison("specCHALLENG", "thu-mo-hinh-moi")


def test_without_a_challenger_the_view_is_empty(repository: SqliteRepository) -> None:
    fill(repository, with_challenger=False)

    view = view_of(repository)

    assert (view.champion_spec, view.items) == (CHAMPION, ())


def test_the_payload_has_every_number_and_the_disclaimer(repository: SqliteRepository) -> None:
    fill_ready(repository, champion=CHAMPION, spec=SPEC)
    view = view_of(repository)

    payload = comparison_payload(view, "vi", page=1, page_size=10)

    assert payload["disclaimer"] == {"vi": VIETNAMESE, "en": ENGLISH}
    assert (payload["champion_spec"], payload["total"]) == (CHAMPION, 1)
    [item] = payload["items"]
    assert [row["horizon"] for row in item["horizons"]] == ["h5", "h20"]
    assert item["horizons"][0]["sessions"] == view.items[0].horizons["h5"].sessions
    assert comparison_payload(view, "vi", page=2, page_size=10)["items"] == []
