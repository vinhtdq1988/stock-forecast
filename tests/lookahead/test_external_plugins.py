"""Bộ test chung tự áp dụng cho mọi phương pháp và chỉ báo thêm ngoài (US5-2).

Đặt plugin vào `plugins/` (hoặc cài entry point) rồi chạy `uv run pytest tests/lookahead` là
plugin được kiểm, không phải viết thêm test. Plugin được nạp và gỡ ngay trong test này, nên
golden test và các test khác chỉ thấy plugin có sẵn.
"""

from collections.abc import Callable
from importlib import metadata
from pathlib import Path

from stock_analysis.cli.composition import PLUGINS_DIR
from stock_analysis.plugin_discovery import discover_plugins
from stock_analysis.registry import BUILTIN, Kind, default_registry
from tests.helpers.analysis import price_table
from tests.helpers.plugins import isolated_plugins
from tests.lookahead import test_analyzers, test_indicators

ROOT = Path(__file__).resolve().parents[2]

ANALYZER_CHECKS = (
    test_analyzers.test_cutting_the_data_at_t_keeps_the_signal_at_t,
    test_analyzers.test_changing_data_after_t_keeps_the_signal_at_t,
    test_analyzers.test_an_event_after_t_changes_no_signal_and_no_price_level,
    test_analyzers.test_two_runs_give_the_same_result,
    test_analyzers.test_the_output_follows_the_contract,
)
INDICATOR_CHECKS = (
    test_indicators.test_rows_before_min_lookback_are_empty,
    test_indicators.test_cutting_the_data_at_t_keeps_the_values_up_to_t,
    test_indicators.test_changing_data_after_t_keeps_the_values_up_to_t,
)


def external(kind: Kind) -> list[str]:
    return [entry.id for entry in default_registry.entries(kind) if entry.origin != BUILTIN]


def _run(check: Callable[..., None], plugin_id: str, *args: object) -> None:
    try:
        check(plugin_id, *args)
    except Exception as error:
        error.add_note(f"plugin “{plugin_id}” không đạt {check.__name__}")
        raise


def check_external_plugins(
    plugins_dir: Path, *, entry_points: tuple[metadata.EntryPoint, ...] | None = None
) -> dict[Kind, list[str]]:
    """Chạy bộ test chung cho mọi plugin ngoài tìm được; trả `id` đã kiểm theo loại."""
    with isolated_plugins():
        discover_plugins(plugins_dir, entry_points=entry_points)
        found: dict[Kind, list[str]] = {
            "analyzer": external("analyzer"),
            "indicator": external("indicator"),
        }
        for plugin_id in found["indicator"]:
            for check in INDICATOR_CHECKS:
                _run(check, plugin_id)
        for plugin_id in found["analyzer"]:
            for series in test_analyzers.SERIES.values():
                for analyzer_check in ANALYZER_CHECKS:
                    _run(analyzer_check, plugin_id, price_table(series))
    return found


def test_every_external_plugin_passes_the_shared_suite() -> None:
    check_external_plugins(ROOT / PLUGINS_DIR)
