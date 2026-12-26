"""Trang diễn biến trọng số theo khung và mốc học (spec 003, US5)."""

from collections.abc import Iterator
from datetime import date
from pathlib import Path

import pytest

from stock_analysis.adapters.storage.sqlite.repository import SqliteRepository
from stock_analysis.web.weights import weights_view
from tests.helpers.challenger_world import CHALLENGER_SPEC, fill
from tests.helpers.learned import event, params, state
from tests.helpers.report_world import SPEC, open_repository


@pytest.fixture
def repository(tmp_path: Path) -> Iterator[SqliteRepository]:
    found = open_repository(tmp_path)
    yield found
    found.close()


def save(repository: SqliteRepository, name: str, cutoff: date, h5: float, h20: float) -> None:
    rest = {"h5": (1 - h5) / 2, "h20": (1 - h20) / 2}
    repository.save_learned_state(
        state(
            name,
            model_spec_version=SPEC,
            cutoff=cutoff,
            params={
                "h5": params(h5, rest["h5"], rest["h5"]),
                "h20": params(h20, rest["h20"], rest["h20"]),
            },
        ),
        [event(name, "created", 0)],
    )


def test_each_horizon_has_its_own_weights_oldest_cutoff_first(
    repository: SqliteRepository,
) -> None:
    save(repository, "sau", date(2024, 5, 31), 0.6, 0.2)
    save(repository, "truoc", date(2024, 4, 30), 0.5, 0.4)
    repository.save_state_events([event("truoc", "approved", 1)])

    [section] = weights_view(repository=repository, champion_spec=SPEC).sections

    assert (section.model_spec_version, section.role) == (SPEC, "champion")
    assert [item.horizon for item in section.horizons] == ["h20", "h5"]
    h5 = section.horizons[1]
    assert h5.methods == ("momentum", "trend", "volatility_breakout")
    assert [(row.cutoff, row.state_id, row.status) for row in h5.rows] == [
        (date(2024, 4, 30), "truoc", "active"),
        (date(2024, 5, 31), "sau", "pending"),
    ]
    assert [row.weights["trend"] for row in h5.rows] == [0.5, 0.6]
    assert [row.weights["trend"] for row in section.horizons[0].rows] == [0.4, 0.2]


def test_a_method_added_later_has_no_weight_in_older_rows(repository: SqliteRepository) -> None:
    save(repository, "truoc", date(2024, 4, 30), 0.5, 0.4)
    more = params().model_copy(update={"weights": {"trend": 0.5, "ml_trend": 0.5}})
    repository.save_learned_state(
        state("sau", model_spec_version=SPEC, params={"h5": more}), [event("sau", "created", 1)]
    )

    [section] = weights_view(repository=repository, champion_spec=SPEC).sections

    h5 = next(item for item in section.horizons if item.horizon == "h5")
    assert "ml_trend" in h5.methods
    assert h5.rows[0].weights.get("ml_trend") is None


def test_open_challengers_have_their_own_section(repository: SqliteRepository) -> None:
    fill(repository, with_challenger=True)

    view = weights_view(repository=repository, champion_spec=SPEC)

    assert [(item.model_spec_version, item.role) for item in view.sections] == [
        (SPEC, "champion"),
        (CHALLENGER_SPEC, "challenger"),
    ]
    assert all(item.horizons == () for item in view.sections)
