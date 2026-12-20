"""Hợp nhất vùng hỗ trợ và kháng cự từ các tín hiệu (F6.02)."""

import pytest

from stock_analysis.aggregators.key_levels import merge_key_levels
from stock_analysis.core.models import KeyLevels, Signal
from tests.helpers.signals import signal


def with_levels(analyzer_id: str, supports: list[float], resistances: list[float]) -> Signal:
    levels = {"supports": supports, "resistances": resistances}
    return signal(analyzer_id, metadata={"key_levels": levels})


def merge(signals: list[Signal], *, merge_pct: float = 0.01, max_levels: int = 3) -> KeyLevels:
    return merge_key_levels(signals, price=100.0, merge_pct=merge_pct, max_levels=max_levels)


def test_close_levels_from_different_analyzers_become_their_average() -> None:
    result = merge([with_levels("a", [90.0], [110.0]), with_levels("b", [90.6], [110.5, 130.0])])

    assert result.supports == pytest.approx((90.3,))
    assert result.resistances == pytest.approx((110.25, 130.0))


def test_a_group_does_not_grow_into_a_chain() -> None:
    result = merge([with_levels("a", [], [110.0, 111.0, 112.0])])

    assert result.resistances == pytest.approx((110.5, 112.0))


def test_only_the_nearest_levels_are_kept_nearest_first() -> None:
    result = merge(
        [with_levels("a", [60.0, 95.0, 80.0, 70.0], [140.0, 105.0, 120.0])], max_levels=2
    )

    assert result.supports == (95.0, 80.0)
    assert result.resistances == (105.0, 120.0)


def test_levels_on_the_wrong_side_are_moved_and_the_price_itself_is_dropped() -> None:
    result = merge([with_levels("a", [105.0, 100.0], [95.0])])

    assert result == KeyLevels(supports=(95.0,), resistances=(105.0,))


def test_levels_near_the_price_on_both_sides_are_not_merged() -> None:
    result = merge([with_levels("a", [99.8], [100.2])])

    assert result == KeyLevels(supports=(99.8,), resistances=(100.2,))


def test_signals_without_levels_give_nothing() -> None:
    assert merge([signal("a"), with_levels("b", [], [])]) == KeyLevels()
