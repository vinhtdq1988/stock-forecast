"""Lọc và ghim mã ở trang tổng quan."""

from types import SimpleNamespace
from typing import Any, cast

import pytest

from stock_analysis.web.overview_filter import (
    OverviewFilter,
    read_favorites,
    visible_symbols,
    write_favorites,
)
from stock_analysis.web.views import OverviewView


def cell(symbol: str, horizon: str, label: str, uncertain: bool = False) -> Any:
    return SimpleNamespace(symbol=symbol, horizon=horizon, label=label, uncertain=uncertain)


VIEW = OverviewView(
    session=None,
    model_spec_version=None,
    horizons=("h5", "h20"),
    symbols=("MBB", "SSI", "VCB", "VNM"),
    cells=cast(
        Any,
        (
            cell("MBB", "h5", "UP"),
            cell("MBB", "h20", "DOWN"),
            cell("SSI", "h5", "SIDEWAYS", uncertain=True),
            cell("SSI", "h20", "UP"),
            cell("VCB", "h5", "DOWN"),
        ),
    ),
    missing=(),
    calibrated=False,
    names={"MBB": "Ngân hàng Quân đội", "VNM": "Sữa Việt Nam"},
)


@pytest.mark.parametrize(
    ("chosen", "expected"),
    [
        (OverviewFilter(), ("MBB", "SSI", "VCB", "VNM")),
        (OverviewFilter(text="v"), ("VCB", "VNM")),
        (OverviewFilter(text=" quan doi "), ("MBB",)),
        (OverviewFilter(text="Sữa"), ("VNM",)),
        (OverviewFilter(trend="UP"), ("MBB", "SSI")),
        (OverviewFilter(trend="DOWN"), ("MBB", "VCB")),
        (OverviewFilter(trend="uncertain"), ("SSI",)),
        (OverviewFilter(trend="none"), ("VCB", "VNM")),
        (OverviewFilter(text="v", trend="DOWN"), ("VCB",)),
        (OverviewFilter(pinned_only=True), ()),
    ],
)
def test_every_condition_must_match(chosen: OverviewFilter, expected: tuple[str, ...]) -> None:
    assert visible_symbols(VIEW, chosen, frozenset()) == expected


def test_pinned_symbols_come_first_in_the_configured_order() -> None:
    pinned = frozenset({"VNM", "SSI"})

    assert visible_symbols(VIEW, OverviewFilter(), pinned) == ("SSI", "VNM", "MBB", "VCB")
    assert visible_symbols(VIEW, OverviewFilter(pinned_only=True), pinned) == ("SSI", "VNM")


def test_the_cookie_keeps_only_known_symbols() -> None:
    stored = write_favorites({"VNM", "MBB"})

    assert read_favorites(stored, VIEW.symbols) == {"VNM", "MBB"}
    assert read_favorites("MBB.<b>.XXX", VIEW.symbols) == {"MBB"}
    assert read_favorites(None, VIEW.symbols) == frozenset()
