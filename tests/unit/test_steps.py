"""Danh sách bước của pipeline và `parse_steps` (FR-006)."""

import pytest

from stock_analysis.core.errors import ConfigError
from stock_analysis.pipeline.steps import STEP_ORDER, parse_steps


def test_the_canonical_order_ends_with_the_post_steps() -> None:
    assert STEP_ORDER == (
        "ingest",
        "quality",
        "adjust",
        "analyze",
        "evaluate",
        "monitor",
        "learn",
        "report",
    )


def test_a_list_is_returned_in_the_canonical_order() -> None:
    assert parse_steps("evaluate,monitor") == ("evaluate", "monitor")
    assert parse_steps("monitor,evaluate") == ("evaluate", "monitor")


def test_spaces_and_repeated_names_are_ignored() -> None:
    assert parse_steps(" report , ingest,report ,  ") == ("ingest", "report")


def test_every_step_can_be_selected_at_once() -> None:
    assert parse_steps(",".join(reversed(STEP_ORDER))) == STEP_ORDER


def test_an_unknown_name_is_rejected_with_the_valid_names() -> None:
    with pytest.raises(ConfigError) as caught:
        parse_steps("evaluate,deploy")

    message = str(caught.value)
    assert "deploy" in message
    assert all(step in message for step in STEP_ORDER)


@pytest.mark.parametrize("text", ["", "  ", ",", " , "])
def test_an_empty_list_is_rejected_with_the_valid_names(text: str) -> None:
    with pytest.raises(ConfigError) as caught:
        parse_steps(text)

    assert all(step in str(caught.value) for step in STEP_ORDER)
