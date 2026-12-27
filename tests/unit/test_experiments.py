"""Đăng ký, sửa, đóng thí nghiệm và so ngưỡng đang dùng với bản đã đăng ký."""

from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from stock_analysis.adapters.storage.sqlite.repository import SqliteRepository
from stock_analysis.config.schema import AppConfig
from stock_analysis.core.calendar import TradingCalendar
from stock_analysis.core.errors import ConfigError
from stock_analysis.core.models import EXPLORATION, PHASE_RULE, HoldoutUsage
from stock_analysis.pipeline.backtest import BacktestRequest, _check_request
from stock_analysis.pipeline.experiments import (
    LATE_KEYS,
    close_experiment,
    compare_thresholds,
    edit_experiment,
    latest_registered,
    lock_experiment,
    register_experiment,
    require_same_structure,
    thresholds_snapshot,
)
from tests.helpers.pipeline_world import create_world

NOW = datetime(2026, 12, 20, 15, 0, tzinfo=UTC)
# Các số của rào chắn tự học (US6). `enabled`, `auto_apply`, số phiên nhắc duyệt không phải ngưỡng.
LEARNING_KEYS = {
    "learning.refit_every",
    "learning.min_samples",
    "learning.min_effective_samples",
    "learning.shrinkage",
    "learning.weight_bounds",
    "learning.max_weight_delta",
    "learning.noninferiority_window",
    "learning.noninferiority_margin",
    "learning.calibration",
}
# Cổng promotion (spec 003). Số challenger tối đa là cách vận hành, không phải ngưỡng.
CHALLENGER_KEYS = {
    "champion_challenger.min_shadow_sessions",
    "champion_challenger.non_inferiority_margin",
}

# Quy tắc mua bán và quy tắc quyết định (spec 004). Đường dẫn file quy tắc là cách vận hành.
SIMULATION_KEYS = {
    "simulation.capital",
    "simulation.target_weight",
    "simulation.signal_fields",
    "simulation.rules",
    "simulation.liquidity",
    "simulation.risk",
    "simulation.filters",
    "simulation.variants",
    "simulation.costs",
    "simulation.decision_rule",
}


class Ledger:
    """Kho dữ liệu trống, cấu hình mặc định và lịch thật."""

    def __init__(self, directory: Path) -> None:
        world = create_world(directory)
        self.repository: SqliteRepository = world.repository
        self.config: AppConfig = world.config
        self.calendar: TradingCalendar = world.calendar

    def register(self, name: str = "a", **changes: Any):
        arguments: dict[str, Any] = {
            "experiment_id": name,
            "hypothesis": "h5 tốt hơn đoán mò",
            "criteria": "theo quy tắc quyết định",
            "now": NOW,
        }
        return register_experiment(
            self.repository,
            config=self.config,
            calendar=self.calendar,
            **{**arguments, **changes},
        )

    def edit(self, name: str = "a", **changes: Any):
        return edit_experiment(
            self.repository,
            config=self.config,
            calendar=self.calendar,
            experiment_id=name,
            **changes,
        )


@pytest.fixture
def ledger(tmp_path: Path) -> Iterator[Ledger]:
    found = Ledger(tmp_path / "world")
    yield found
    found.repository.close()


def reusable_ids() -> tuple[str, ...]:
    return tuple(f"{year}H{half}" for year in range(2017, 2025) for half in (1, 2))


def test_registering_captures_thresholds_and_the_unlocked_windows(ledger: Ledger) -> None:
    saved = ledger.register()

    assert saved.data_region == reusable_ids()
    assert saved.status == "registered"
    assert saved.registered_thresholds == thresholds_snapshot(ledger.config)
    assert ledger.repository.get_experiment("a") == saved


def test_the_snapshot_holds_every_threshold_and_the_phase_rule(ledger: Ledger) -> None:
    found = thresholds_snapshot(ledger.config)

    expected = {
        "quality.price_jump_tolerance",
        "quality.max_zero_volume_streak",
        "quality.min_history_sessions",
        "quality.source_mismatch_threshold",
        "analysis.history_start",
        "aggregator.min_signals",
        "aggregator.p_min",
        "aggregator.agreement_min",
        "analyzers.trend.dead_zone",
        "labels.horizons",
        "labels.method",
        "labels.k",
        "labels.fixed_pct",
        "backtest.test_windows",
        "backtest.window",
        "backtest.min_train_sessions",
        "backtest.refit_every",
        "backtest.embargo",
        "backtest.random_baseline_draws",
        "backtest.bootstrap",
        "backtest.seed",
        "significance.alpha",
        "significance.correction",
        "significance.min_occurrences",
        "significance.permutations",
        "sensitivity.oos_windows",
        "sensitivity.max_is_oos_gap",
        "sensitivity.stable_band",
        "sensitivity.min_stable_share",
        "sensitivity.max_param_ratio",
        *LEARNING_KEYS,
        *CHALLENGER_KEYS,
        *SIMULATION_KEYS,
        "universe.symbols",
        "phase_rule",
    }
    assert set(found) == expected
    assert found["phase_rule"] == PHASE_RULE


def test_a_consumed_window_is_part_of_the_default_region(ledger: Ledger) -> None:
    ledger.register("first")
    ledger.repository.save_config_version(_config_version())
    ledger.repository.record_holdout(
        HoldoutUsage(
            window_id="2025H1",
            experiment_id="first",
            run_id="00000000-0000-0000-0000-000000000001",
            config_version="cfg",
            opened_at=NOW,
        )
    )

    assert ledger.register("second").data_region == (*reusable_ids(), "2025H1")


def _config_version():
    from stock_analysis.core.models import ConfigVersion

    return ConfigVersion(
        config_version="cfg", model_spec_version="spec", snapshot={}, first_seen_at=NOW
    )


@pytest.mark.parametrize(
    ("region", "words"), [(["2025H1"], "khóa"), (["1999H1"], "2017H1"), ([], "cửa sổ")]
)
def test_a_locked_unknown_or_empty_region_is_refused(
    ledger: Ledger, region: list[str], words: str
) -> None:
    with pytest.raises(ConfigError, match=words):
        ledger.register(data_region=region)

    assert ledger.repository.get_experiment("a") is None


@pytest.mark.parametrize("name", ["a", EXPLORATION, "  "])
def test_an_id_that_exists_or_is_blank_is_refused(ledger: Ledger, name: str) -> None:
    ledger.register("a")

    with pytest.raises(ConfigError):
        ledger.register(name, hypothesis="khác")

    found = ledger.repository.get_experiment("a")
    assert found is not None
    assert found.hypothesis == "h5 tốt hơn đoán mò"


def test_text_can_be_edited_before_the_first_result(ledger: Ledger) -> None:
    ledger.register()

    changed = ledger.edit(criteria="tiêu chí mới", data_region=["2017H1"])

    assert (changed.success_criteria, changed.data_region) == ("tiêu chí mới", ("2017H1",))
    assert changed.hypothesis == "h5 tốt hơn đoán mò"
    assert ledger.repository.get_experiment("a") == changed


@pytest.mark.parametrize("field", ["hypothesis", "criteria"])
def test_editing_after_a_result_is_refused(ledger: Ledger, field: str) -> None:
    ledger.register()
    lock_experiment(ledger.repository, "a", result="h5: inconclusive")
    before = ledger.repository.get_experiment("a")

    with pytest.raises(ConfigError, match="đã có kết quả"):
        ledger.edit(**{field: "khác"})

    assert ledger.repository.get_experiment("a") == before
    assert before is not None
    assert (before.status, before.result) == ("locked", "h5: inconclusive")


def test_exploration_is_never_locked_edited_or_closed(ledger: Ledger) -> None:
    lock_experiment(ledger.repository, EXPLORATION, result="x")

    found = ledger.repository.get_experiment(EXPLORATION)
    assert found is not None
    assert found.status == "registered"
    with pytest.raises(ConfigError):
        ledger.edit(EXPLORATION, criteria="khác")
    with pytest.raises(ConfigError):
        close_experiment(ledger.repository, EXPLORATION, "accepted")


def test_closing_needs_a_result_and_a_valid_decision(ledger: Ledger) -> None:
    ledger.register()

    with pytest.raises(ConfigError, match="kết quả"):
        close_experiment(ledger.repository, "a", "accepted")
    lock_experiment(ledger.repository, "a", result="x")
    for decision in (None, "có lẽ"):
        with pytest.raises(ConfigError, match="accepted"):
            close_experiment(ledger.repository, "a", decision)
    closed = close_experiment(ledger.repository, "a", "rejected")

    assert (closed.status, closed.decision) == ("closed", "rejected")
    with pytest.raises(ConfigError):
        close_experiment(ledger.repository, "a", "accepted")


def test_an_unknown_experiment_is_refused(ledger: Ledger) -> None:
    with pytest.raises(ConfigError, match="khong-co"):
        ledger.edit("khong-co", criteria="x")


def test_the_latest_registration_is_the_reference_for_exploration(ledger: Ledger) -> None:
    assert latest_registered(ledger.repository) is None

    ledger.register("older")
    ledger.register("newer", now=NOW.replace(hour=16))

    found = latest_registered(ledger.repository)
    assert found is not None
    assert found.experiment_id == "newer"


def with_section(config: AppConfig, section: str, **changes: Any) -> AppConfig:
    updated = getattr(config, section).model_copy(update=changes)
    return config.model_copy(update={section: updated})


def with_dead_zone(config: AppConfig, value: float) -> AppConfig:
    analyzers = tuple(
        item.model_copy(update={"params": {**item.params, "dead_zone": value}})
        if item.id == "trend"
        else item
        for item in config.analyzers
    )
    return config.model_copy(update={"analyzers": analyzers})


def test_only_the_changed_keys_are_listed(ledger: Ledger) -> None:
    registered = thresholds_snapshot(ledger.config)
    changed = with_section(ledger.config, "aggregator", p_min=0.5)
    changed = with_section(changed, "labels", k=0.7)

    same = compare_thresholds(thresholds_snapshot(ledger.config), registered)
    diff = compare_thresholds(thresholds_snapshot(changed), registered)

    assert (same.keys, same.seed) == ((), None)
    assert (diff.keys, diff.seed) == (("aggregator.p_min", "labels.k"), None)


def test_workers_is_not_a_difference_and_seed_is_reported_apart(ledger: Ledger) -> None:
    registered = thresholds_snapshot(ledger.config)

    workers = with_section(ledger.config, "backtest", workers=7)
    seed = with_section(ledger.config, "backtest", seed=1)

    assert compare_thresholds(thresholds_snapshot(workers), registered).keys == ()
    diff = compare_thresholds(thresholds_snapshot(seed), registered)
    assert (diff.keys, diff.seed) == ((), (20261219, 1))


def test_a_changed_significance_alpha_is_reported_as_changed(ledger: Ledger) -> None:
    registered = thresholds_snapshot(ledger.config)

    changed = thresholds_snapshot(with_section(ledger.config, "significance", alpha=0.2))

    assert compare_thresholds(changed, registered).keys == ("significance.alpha",)


def test_an_experiment_registered_before_significance_existed_is_not_refused(
    ledger: Ledger,
) -> None:
    old = {
        key: value
        for key, value in thresholds_snapshot(ledger.config).items()
        if not key.startswith("significance.")
    }

    diff = compare_thresholds(thresholds_snapshot(ledger.config), old)

    assert diff.keys == ()
    assert {"significance.alpha", "significance.permutations"} <= set(LATE_KEYS)


def test_a_late_key_that_was_registered_and_changed_still_counts(ledger: Ledger) -> None:
    old = thresholds_snapshot(ledger.config)

    changed = thresholds_snapshot(with_section(ledger.config, "significance", permutations=500))

    assert compare_thresholds(changed, old).keys == ("significance.permutations",)


def test_a_changed_sensitivity_threshold_is_reported_as_changed(ledger: Ledger) -> None:
    registered = thresholds_snapshot(ledger.config)

    changed = thresholds_snapshot(with_section(ledger.config, "sensitivity", stable_band=0.5))

    assert compare_thresholds(changed, registered).keys == ("sensitivity.stable_band",)


def test_an_experiment_registered_before_sensitivity_existed_is_not_refused(
    ledger: Ledger,
) -> None:
    old = {
        key: value
        for key, value in thresholds_snapshot(ledger.config).items()
        if not key.startswith("sensitivity.")
    }

    assert compare_thresholds(thresholds_snapshot(ledger.config), old).keys == ()
    assert {"sensitivity.oos_windows", "sensitivity.max_param_ratio"} <= set(LATE_KEYS)


def test_a_changed_learning_guard_is_reported_as_changed(ledger: Ledger) -> None:
    registered = thresholds_snapshot(ledger.config)

    changed = with_section(ledger.config, "learning", noninferiority_margin=0.02)
    operational = with_section(
        ledger.config, "learning", enabled=True, auto_apply=True, approval_reminder_sessions=9
    )

    assert compare_thresholds(thresholds_snapshot(changed), registered).keys == (
        "learning.noninferiority_margin",
    )
    assert compare_thresholds(thresholds_snapshot(operational), registered).keys == ()


def test_an_experiment_registered_before_learning_existed_is_not_refused(ledger: Ledger) -> None:
    current = thresholds_snapshot(ledger.config)
    old = {key: value for key, value in current.items() if not key.startswith("learning.")}

    assert compare_thresholds(current, old).keys == ()
    assert set(LATE_KEYS) >= LEARNING_KEYS


@pytest.mark.parametrize(
    ("section", "field", "value"),
    [
        ("champion_challenger", "non_inferiority_margin", 0.05),
        ("champion_challenger", "min_shadow_sessions", 10),
        ("significance", "alpha", 0.2),
    ],
)
def test_changing_a_promotion_threshold_after_registration_is_found(
    ledger: Ledger, section: str, field: str, value: float
) -> None:
    registered = ledger.register().registered_thresholds
    assert registered is not None

    changed = thresholds_snapshot(with_section(ledger.config, section, **{field: value}))

    assert compare_thresholds(changed, registered).keys == (f"{section}.{field}",)


def test_the_number_of_challengers_is_not_a_threshold(ledger: Ledger) -> None:
    changed = with_section(ledger.config, "champion_challenger", max_challengers=1)

    assert thresholds_snapshot(changed) == thresholds_snapshot(ledger.config)


def test_an_experiment_registered_before_challengers_existed_is_not_refused(
    ledger: Ledger,
) -> None:
    current = thresholds_snapshot(ledger.config)
    old = {key: value for key, value in current.items() if key not in CHALLENGER_KEYS}

    assert compare_thresholds(current, old).keys == ()
    assert set(LATE_KEYS) >= CHALLENGER_KEYS


def test_a_structure_other_than_the_registered_one_is_refused(ledger: Ledger) -> None:
    experiment = ledger.register(spec_version="aaaaaaaaaaaa")

    require_same_structure(experiment, "aaaaaaaaaaaa")
    with pytest.raises(ConfigError, match=r"aaaaaaaaaaaa.*bbbbbbbbbbbb"):
        require_same_structure(experiment, "bbbbbbbbbbbb")


def test_an_experiment_without_a_registered_spec_is_not_checked(ledger: Ledger) -> None:
    experiment = ledger.register()

    assert experiment.registered_spec is None
    require_same_structure(experiment, "bbbbbbbbbbbb")


@pytest.mark.parametrize("request_", [{"ablation": True}, {"grid": {}}])
def test_ablation_and_sensitivity_refuse_exploration(
    ledger: Ledger, request_: dict[str, Any]
) -> None:
    exploration = ledger.repository.get_experiment(EXPLORATION)
    assert exploration is not None

    with pytest.raises(ConfigError, match="đăng ký"):
        _check_request(exploration, BacktestRequest(**request_))


def with_symbols(config: AppConfig, *names: str) -> AppConfig:
    first = config.universe.symbols[0]
    symbols = tuple(first.model_copy(update={"symbol": name}) for name in names)
    return with_section(config, "universe", symbols=symbols)


def test_changing_the_trading_rules_after_registration_is_found(ledger: Ledger) -> None:
    registered = thresholds_snapshot(ledger.config)
    risk = ledger.config.simulation.risk.model_copy(update={"stop_atr": 3.0})

    changed = thresholds_snapshot(with_section(ledger.config, "simulation", risk=risk))
    moved = with_section(ledger.config, "simulation", trading_rules_file=Path("x.yaml"))

    assert compare_thresholds(changed, registered).keys == ("simulation.risk",)
    assert compare_thresholds(thresholds_snapshot(moved), registered).keys == ()


def test_changing_the_decision_rule_after_registration_is_found(ledger: Ledger) -> None:
    current = thresholds_snapshot(ledger.config)
    registered = {**current, "simulation.decision_rule": {"variant": "no_risk"}}

    assert compare_thresholds(current, registered).keys == ("simulation.decision_rule",)


def test_changing_the_symbol_list_after_registration_is_found(ledger: Ledger) -> None:
    registered = thresholds_snapshot(with_symbols(ledger.config, "MBB", "SSI"))
    reordered = thresholds_snapshot(with_symbols(ledger.config, "SSI", "MBB"))
    longer = thresholds_snapshot(with_symbols(ledger.config, "MBB", "SSI", "VCB"))

    assert compare_thresholds(reordered, registered).keys == ()
    assert compare_thresholds(longer, registered).keys == ("universe.symbols",)


def test_an_old_experiment_is_about_the_five_pilot_symbols(ledger: Ledger) -> None:
    pilot = thresholds_snapshot(with_symbols(ledger.config, "MBB", "SSI", "STB", "VCB", "VNM"))
    old = {
        key: value
        for key, value in pilot.items()
        if key != "universe.symbols" and key not in SIMULATION_KEYS
    }
    more = thresholds_snapshot(
        with_symbols(ledger.config, "MBB", "SSI", "STB", "VCB", "VNM", "FPT")
    )

    assert compare_thresholds(pilot, old).keys == ()
    assert compare_thresholds(more, old).keys == ("universe.symbols",)


def test_the_dead_zone_of_the_trend_analyzer_is_a_threshold(ledger: Ledger) -> None:
    registered = thresholds_snapshot(ledger.config)

    changed = thresholds_snapshot(with_dead_zone(ledger.config, 0.3))

    assert compare_thresholds(changed, registered).keys == ("analyzers.trend.dead_zone",)
