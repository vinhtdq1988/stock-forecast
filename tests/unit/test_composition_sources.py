"""Dựng nguồn giá và nguồn dự phòng: plugin cũ không vỡ, `symbols` chỉ đến adapter khai báo nó."""

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from stock_analysis.cli.composition import AppContext
from stock_analysis.core.errors import ConfigError
from stock_analysis.core.models import ActionBatch
from stock_analysis.registry import register_datasource
from tests.helpers.analysis_world import app_context
from tests.helpers.pipeline_world import World, create_world
from tests.helpers.plugins import isolated_plugins

SYMBOLS = ["MBB", "SSI", "STB", "VCB", "VNM"]


class OldStyle:
    """Plugin cũ: không khai báo `symbols`."""

    id = "old_style"
    version = "1"

    def __init__(self, *, settings: Any, store: Any, calendar: Any, clock: Any, index_codes: Any):
        self.settings = settings


class WantsSymbols:
    """Adapter API: cần danh sách mã mà `fetch(session)` không truyền."""

    id = "wants_symbols"
    version = "1"

    def __init__(
        self,
        *,
        settings: Any,
        store: Any,
        calendar: Any,
        clock: Any,
        index_codes: Any,
        symbols: Any,
    ):
        self.symbols = tuple(symbols)


@pytest.fixture
def context(tmp_path: Path) -> Iterator[tuple[AppContext, World]]:
    world = create_world(tmp_path / "world")
    with isolated_plugins():
        register_datasource("old_style")(OldStyle)
        register_datasource("wants_symbols")(WantsSymbols)
        yield app_context(world), world
    world.repository.close()


def with_sources(context: AppContext, primary: str, fallback: tuple[str, ...]) -> AppContext:
    settings = context.config.data_source.model_copy(
        update={"primary": primary, "fallback": fallback}
    )
    config = context.config.model_copy(update={"data_source": settings})
    return AppContext(
        config=config,
        files=context.files,
        clock=context.clock,
        repository=context.repository,
        base_dir=context.base_dir,
    )


def test_an_adapter_without_symbols_is_built_as_before(
    context: tuple[AppContext, World],
) -> None:
    app, _ = context

    source = app.data_source("old_style")

    assert isinstance(source, OldStyle)


def test_an_adapter_that_declares_symbols_receives_the_configured_list(
    context: tuple[AppContext, World],
) -> None:
    app, _ = context

    source = app.data_source("wants_symbols")

    assert isinstance(source, WantsSymbols)
    assert source.symbols == tuple(SYMBOLS)


def test_fallback_sources_follow_the_configured_order(
    context: tuple[AppContext, World],
) -> None:
    app, _ = context
    configured = with_sources(app, "csv_cafef", ("wants_symbols", "old_style"))

    assert [source.id for source in configured.fallback_sources()] == [
        "wants_symbols",
        "old_style",
    ]


def test_no_fallback_gives_an_empty_list(context: tuple[AppContext, World]) -> None:
    app, _ = context

    assert app.fallback_sources() == []


class Events:
    """Nguồn sự kiện ngoài giả."""

    id = "events"

    def load(self, symbols: Any) -> ActionBatch:
        return ActionBatch()


class WithEvents(OldStyle):
    """Plugin khai báo có sự kiện doanh nghiệp."""

    id = "with_events"

    def external_actions(self) -> Events:
        return Events()


def test_without_a_declaring_source_there_is_no_external_actions(
    context: tuple[AppContext, World],
) -> None:
    app, _ = context

    assert app.external_actions() is None
    assert app.action_sources().external is None


def test_a_declaring_primary_or_fallback_source_gives_external_actions(
    context: tuple[AppContext, World],
) -> None:
    app, _ = context
    register_datasource("with_events")(WithEvents)

    as_fallback = with_sources(app, "csv_cafef", ("old_style", "with_events"))
    as_primary = with_sources(app, "with_events", ())

    assert isinstance(as_fallback.external_actions(), Events)
    assert isinstance(as_primary.external_actions(), Events)


def test_a_fallback_pointing_to_a_missing_plugin_is_a_config_error(
    context: tuple[AppContext, World],
) -> None:
    app, _ = context
    configured = with_sources(app, "csv_cafef", ("khong_co",))

    with pytest.raises(ConfigError, match="khong_co"):
        configured.fallback_sources()
