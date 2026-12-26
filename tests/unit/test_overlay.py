"""File phủ của challenger: chỉ thay bốn mục được phép, kết quả vẫn qua kiểm tra cấu hình."""

from pathlib import Path

import pytest

from stock_analysis.config.overlay import apply_overlay, check_overlay, read_overlay
from stock_analysis.config.schema import AppConfig
from stock_analysis.core.errors import ConfigError
from tests.unit.test_config_version import config, defaults


@pytest.fixture
def base() -> AppConfig:
    return config()


def test_an_empty_overlay_gives_exactly_the_base_configuration(base: AppConfig) -> None:
    assert apply_overlay(base, {}) == base


def test_the_four_allowed_sections_are_applied(base: AppConfig) -> None:
    only_trend = [{"id": "trend", "enabled": True, "weight": 2.0}]
    overlay = {
        "analyzers": only_trend,
        "aggregator": {"min_signals": 1},
        "indicators": {"rsi": {"n": 10}},
        "learning": {"enabled": True},
    }

    found = apply_overlay(base, overlay)

    # Danh sách bị thay cả, từ điển được ghép theo khóa.
    assert [(item.id, item.weight) for item in found.analyzers] == [("trend", 2.0)]
    assert found.aggregator.min_signals == 1
    assert found.aggregator.p_min == base.aggregator.p_min
    assert found.indicators == {"rsi": {"n": 10}}
    assert found.learning.enabled
    assert found.learning.refit_every == base.learning.refit_every
    assert found.labels == base.labels


@pytest.mark.parametrize("section", ["labels", "backtest", "universe", "champion_challenger", "x"])
def test_any_other_section_is_rejected_by_name(section: str) -> None:
    with pytest.raises(ConfigError, match=section):
        check_overlay({section: {}, "aggregator": {}})


def test_the_result_is_checked_like_any_configuration(base: AppConfig) -> None:
    with pytest.raises(ConfigError) as caught:
        apply_overlay(base, {"aggregator": {"p_min": 0.1}})
    assert [issue.path for issue in caught.value.issues] == ["aggregator.p_min"]
    with pytest.raises(ConfigError):
        apply_overlay(base, {"learning": {"unknown": 1}})


def test_the_base_configuration_is_not_changed(base: AppConfig) -> None:
    apply_overlay(base, {"aggregator": {"min_signals": 1}})

    assert base == config(defaults())


def test_an_overlay_file_is_read_and_checked(tmp_path: Path) -> None:
    path = tmp_path / "overlay.yaml"
    path.write_text("aggregator: {min_signals: 1}\n", encoding="utf-8")
    assert read_overlay(path) == {"aggregator": {"min_signals": 1}}

    path.write_text("labels: {k: 1.0}\n", encoding="utf-8")
    with pytest.raises(ConfigError, match="labels"):
        read_overlay(path)
    with pytest.raises(ConfigError, match=r"missing\.yaml"):
        read_overlay(tmp_path / "missing.yaml")
