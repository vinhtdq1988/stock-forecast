"""Schema cấu hình: khóa lạ, thiếu khóa, sai kiểu, ngoài miền giá trị và quy tắc kiểm tra chéo."""

import re
from collections.abc import Callable
from datetime import date, time
from pathlib import Path
from typing import Any

import pytest
import yaml
from pydantic import ValidationError

from stock_analysis.config.schema import (
    BUILTIN_ANALYZER_PARAMS,
    ApiClientConfig,
    parse_config,
)
from stock_analysis.config.version import config_version, model_spec_version
from stock_analysis.core.errors import ConfigError

CONTRACT = (
    Path(__file__).resolve().parents[2]
    / "specs"
    / "001-trend-forecast-poc"
    / "contracts"
    / "config.md"
)

Data = dict[str, Any]


def contract_defaults() -> Data:
    """Khối YAML “Giá trị mặc định” trong hợp đồng cấu hình."""
    match = re.search(r"```yaml\n(.*?)```", CONTRACT.read_text(encoding="utf-8"), re.DOTALL)
    assert match is not None
    data: Data = yaml.safe_load(match.group(1))
    return data


def set_key(data: Any, path: str, value: Any) -> None:
    """Đặt giá trị theo đường dẫn dạng `analyzers.0.params.dead_zone`."""
    *parents, last = path.split(".")
    for part in parents:
        data = data[int(part)] if isinstance(data, list) else data[part]
    data[int(last) if isinstance(data, list) else last] = value


def issue_paths(data: Data) -> list[str]:
    with pytest.raises(ConfigError) as error:
        parse_config(data)
    return [issue.path for issue in error.value.issues]


def test_contract_defaults_are_valid() -> None:
    config = parse_config(contract_defaults())

    assert [s.symbol for s in config.universe.symbols] == ["MBB", "SSI", "STB", "VCB", "VNM"]
    assert config.market_rules.data_cutoff_time == time(15, 15)
    assert config.analysis.history_start == date(2015, 1, 1)
    assert config.labels.horizons == {"h5": 5, "h20": 20}


def test_optional_symbol_keys_have_defaults() -> None:
    symbol = parse_config(contract_defaults()).universe.symbols[0]

    assert (symbol.name, symbol.is_vn30, symbol.suspended_from) == ("", True, None)


def test_models_are_immutable() -> None:
    config = parse_config(contract_defaults())

    with pytest.raises(ValidationError):
        config.labels.k = 1.0
    with pytest.raises(ValidationError):
        config.storage = config.storage


@pytest.mark.parametrize(
    "path",
    ["surprise", "storage.surprise", "universe.symbols.0.surprise", "analyzers.0.params.surprise"],
)
def test_unknown_key_is_rejected_with_its_path(path: str) -> None:
    data = contract_defaults()
    set_key(data, path, 1)

    assert any(found.endswith("surprise") for found in issue_paths(data))


@pytest.mark.parametrize(
    ("group", "key"),
    [("labels", "k"), ("storage", "db_path"), ("backtest", "seed"), ("schedule", "active_from")],
)
def test_missing_key_is_rejected_with_its_path(group: str, key: str) -> None:
    data = contract_defaults()
    del data[group][key]

    assert f"{group}.{key}" in issue_paths(data)


@pytest.mark.parametrize(
    ("path", "value"),
    [
        ("labels.k", "0.5"),
        ("backtest.seed", 1.5),
        ("analysis.history_start", "hôm qua"),
        ("market_rules.open_time", "9 giờ"),
        ("data_source.csv_cafef.auto_download", "yes please"),
        ("labels.k", 0),
        ("labels.horizons.h5", 0),
        ("labels.method", "magic"),
        ("aggregator.p_min", 0.3),
        ("aggregator.p_min", 1.1),
        ("aggregator.agreement_min", 1.5),
        ("market_rules.timezone", "Sao/Hoa"),
        ("market_rules.exchanges.HOSE.price_band", 0),
        ("data_source.csv_cafef.format.price_multiplier", 0),
        ("analyzers.0.params.dead_zone", 0),
        ("analyzers.0.params.component_weights.h5.ma", -1),
        ("analyzers.1.params.rsi_low", 55),
        ("analyzers.1.params.rsi_high", 45),
        ("analyzers.1.params.cci_limit", 0),
        ("analyzers.1.params.overextension_penalty", 1),
        ("analyzers.1.params.min_strength", 0),
        ("analyzers.1.params.divergence_confidence", 1.5),
        ("analyzers.2.params.breakout_atr_mult", 0),
        ("analyzers.2.params.squeeze_confidence", 1.2),
    ],
)
def test_wrong_type_or_range_is_rejected_with_its_path(path: str, value: Any) -> None:
    data = contract_defaults()
    set_key(data, path, value)

    assert any(found.startswith(path) for found in issue_paths(data)), issue_paths(data)


def _adx_flat_not_below_trend(data: Data) -> None:
    set_key(data, "analyzers.0.params.adx_flat", 25)


def _zero_component_weights(data: Data) -> None:
    weights = dict.fromkeys(("ma", "macd", "dmi", "ichimoku", "dow"), 0)
    set_key(data, "analyzers.0.params.component_weights.h20", weights)


def _stochastic_bounds_swapped(data: Data) -> None:
    set_key(data, "analyzers.1.params.stoch_low", 90)


def _base_above_squeeze_confidence(data: Data) -> None:
    set_key(data, "analyzers.2.params.base_confidence", 0.9)


def _locked_from_inside_a_window(data: Data) -> None:
    set_key(data, "backtest.test_windows.locked_from", date(2025, 3, 1))


def _duplicate_column_name(data: Data) -> None:
    set_key(data, "data_source.csv_cafef.format.columns.open", "<Close>")


def _missing_column(data: Data) -> None:
    del data["data_source"]["csv_cafef"]["format"]["columns"]["volume"]


def _duplicate_symbol(data: Data) -> None:
    data["universe"]["symbols"].append(dict(data["universe"]["symbols"][0]))


def _duplicate_analyzer(data: Data) -> None:
    data["analyzers"].append(dict(data["analyzers"][0]))


def _fixed_labels_without_pct(data: Data) -> None:
    data["labels"]["method"] = "fixed"
    del data["labels"]["fixed_pct"]["h20"]


@pytest.mark.parametrize(
    ("change", "path"),
    [
        (_adx_flat_not_below_trend, "analyzers.0"),
        (_zero_component_weights, "analyzers.0"),
        (_stochastic_bounds_swapped, "analyzers.1"),
        (_base_above_squeeze_confidence, "analyzers.2"),
        (_locked_from_inside_a_window, "backtest.test_windows"),
        (_duplicate_column_name, "data_source.csv_cafef.format.columns"),
        (_missing_column, "data_source.csv_cafef.format.columns.volume"),
        (_duplicate_symbol, "universe.symbols"),
        (_duplicate_analyzer, "analyzers"),
        (_fixed_labels_without_pct, "labels"),
    ],
)
def test_cross_field_rules(change: Callable[[Data], None], path: str) -> None:
    data = contract_defaults()
    change(data)

    assert any(found.startswith(path) for found in issue_paths(data)), issue_paths(data)


def test_error_message_lists_path_and_reason() -> None:
    data = contract_defaults()
    set_key(data, "labels.k", -1)

    with pytest.raises(ConfigError) as error:
        parse_config(data)

    assert "labels.k" in str(error.value)
    assert error.value.issues[0].reason


def test_builtin_analyzer_params_are_filled_with_defaults() -> None:
    explicit = parse_config(contract_defaults())
    data = contract_defaults()
    for analyzer in data["analyzers"]:
        del analyzer["params"]

    assert parse_config(data).analyzers == explicit.analyzers


@pytest.mark.parametrize(
    ("name", "expected", "bad"),
    [
        ("volume_wyckoff", {"spike_ratio": 2.0, "min_sessions": 120}, {"mfi_penalty": 1.0}),
        ("patterns", {"peak_tolerance": 0.03, "strength": 0.6}, {"doji_body": 0.5}),
        ("quant", {"hurst_window": 120, "min_sessions": 250}, {"hurst_window": 99}),
        ("ml_trend", {"l2": 0.01, "top_features": 3}, {"l2": 0}),
        ("ml_trend", {"min_edge": 0.05}, {"khoa_la": 1}),
        ("market_context", {"trend_sessions": 50, "min_breadth_symbols": 100}, {"khoa_la": 1}),
        ("market_context", {"flow_sessions": 20}, {"min_breadth_symbols": 5}),
        ("fundamental", {"min_quarters": 8, "roe_high": 0.15}, {"khoa_la": 1}),
        ("fundamental", {"cheap_rank": 0.25}, {"cheap_rank": 0.9}),
    ],
)
def test_new_analyzer_params_have_defaults_and_reject_bad_values(
    name: str, expected: dict[str, float], bad: dict[str, float]
) -> None:
    model = BUILTIN_ANALYZER_PARAMS[name]
    defaults = model().model_dump()

    assert {key: defaults[key] for key in expected} == expected
    with pytest.raises(ValidationError):
        model.model_validate(bad)


def test_ml_trend_defaults_written_out_or_left_empty_are_the_same_model() -> None:
    def version(params: Data) -> str:
        data = contract_defaults()
        data["analyzers"].append(
            {"id": "ml_trend", "enabled": True, "weight": 1.0, "params": params}
        )
        return model_spec_version(parse_config(data), [])

    written = BUILTIN_ANALYZER_PARAMS["ml_trend"]().model_dump()

    assert version({}) == version(written)
    assert version({}) != version({"l2": 0.02})


def test_extra_data_is_off_by_default_and_does_not_change_the_model_spec() -> None:
    data = contract_defaults()
    default = parse_config(data)
    assert default.data_source.extra.model_dump() == {
        "enabled": False,
        "source": None,
        "lookback_days": 30,
    }

    data["data_source"] = {**data["data_source"], "extra": {"enabled": True, "source": "x"}}
    assert model_spec_version(parse_config(data), []) == model_spec_version(default, [])

    data["data_source"] = {**data["data_source"], "extra": {"surprise": 1}}
    assert "data_source.extra.surprise" in issue_paths(data)


def test_sensitivity_has_starting_values_and_rejects_bad_ones() -> None:
    data = contract_defaults()
    del data["sensitivity"]

    assert parse_config(data).sensitivity.model_dump() == {
        "oos_windows": 2,
        "max_is_oos_gap": 0.05,
        "stable_band": 0.01,
        "min_stable_share": 0.25,
        "max_param_ratio": 0.01,
    }
    changed = parse_config({**data, "sensitivity": {"oos_windows": 3}})
    assert model_spec_version(changed, []) == model_spec_version(parse_config(data), [])
    for key, value in (("oos_windows", 0), ("min_stable_share", 1.5), ("unknown", 1)):
        with pytest.raises(ConfigError):
            parse_config({**data, "sensitivity": {key: value}})


def test_params_of_unknown_analyzer_are_left_to_the_plugin() -> None:
    data = contract_defaults()
    data["analyzers"].append({"id": "mine", "enabled": True, "weight": 1.0, "params": {"x": 1}})

    assert parse_config(data).analyzers[-1].params == {"x": 1}


def test_evaluation_tolerance_defaults_to_half_a_percent() -> None:
    config = parse_config(contract_defaults())

    assert config.evaluation.revision_tolerance == 0.005


def test_evaluation_tolerance_can_be_set() -> None:
    data = contract_defaults()
    data["evaluation"] = {"revision_tolerance": 0.01}

    assert parse_config(data).evaluation.revision_tolerance == 0.01


@pytest.mark.parametrize("value", [-0.001, -1])
def test_a_negative_evaluation_tolerance_is_rejected(value: float) -> None:
    data = contract_defaults()
    data["evaluation"] = {"revision_tolerance": value}

    assert "evaluation.revision_tolerance" in issue_paths(data)


def test_an_unknown_evaluation_key_is_rejected_with_its_path() -> None:
    data = contract_defaults()
    data["evaluation"] = {"revision_tolerance": 0.005, "surprise": 1}

    assert "evaluation.surprise" in issue_paths(data)


def test_monitoring_defaults_to_80_percent_disk_and_one_stale_session() -> None:
    config = parse_config(contract_defaults())

    assert config.monitoring.disk_percent_max == 80
    assert config.monitoring.data_stale_sessions == 1


def test_monitoring_can_be_set() -> None:
    data = contract_defaults()
    data["monitoring"] = {"disk_percent_max": 90.5, "data_stale_sessions": 2}

    config = parse_config(data)

    assert (config.monitoring.disk_percent_max, config.monitoring.data_stale_sessions) == (90.5, 2)


def test_a_config_without_monitoring_is_still_valid() -> None:
    data = contract_defaults()
    data.pop("monitoring", None)

    assert parse_config(data).monitoring.disk_percent_max == 80


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("disk_percent_max", -1),
        ("disk_percent_max", 0),
        ("disk_percent_max", 100.5),
        ("data_stale_sessions", -1),
    ],
)
def test_monitoring_values_out_of_range_are_rejected_with_their_path(
    key: str, value: float
) -> None:
    data = contract_defaults()
    data["monitoring"] = {"disk_percent_max": 80, "data_stale_sessions": 1, key: value}

    assert f"monitoring.{key}" in issue_paths(data)


def test_disk_percent_max_accepts_exactly_100() -> None:
    data = contract_defaults()
    data["monitoring"] = {"disk_percent_max": 100, "data_stale_sessions": 1}

    assert parse_config(data).monitoring.disk_percent_max == 100


def test_an_unknown_monitoring_key_is_rejected_with_its_path() -> None:
    data = contract_defaults()
    data["monitoring"] = {"disk_percent_max": 80, "data_stale_sessions": 1, "surprise": 1}

    assert "monitoring.surprise" in issue_paths(data)


def test_monitoring_does_not_change_the_model_spec() -> None:
    components = ("trend@1", "adjustment@1")
    files: dict[str, str | None] = {"calendar": "", "corporate_actions": ""}
    changed = contract_defaults()
    changed["monitoring"] = {"disk_percent_max": 50, "data_stale_sessions": 3}

    first, second = parse_config(contract_defaults()), parse_config(changed)

    assert model_spec_version(first, components) == model_spec_version(second, components)
    assert config_version(first, files) != config_version(second, files)


def test_backup_defaults_to_off_daily_and_keeps_7_4_6() -> None:
    config = parse_config(contract_defaults())

    assert config.backup.enabled is False
    assert (config.backup.every_hours, config.backup.max_age_hours) == (24, 36)
    assert (config.backup.keep_daily, config.backup.keep_weekly, config.backup.keep_monthly) == (
        7,
        4,
        6,
    )


def test_a_config_without_backup_is_still_valid() -> None:
    data = contract_defaults()
    data.pop("backup", None)

    assert parse_config(data).backup.enabled is False


def test_backup_can_be_turned_on_with_other_values() -> None:
    data = contract_defaults()
    data["backup"] = {
        "enabled": True,
        "every_hours": 12,
        "max_age_hours": 12,
        "keep_daily": 3,
        "keep_weekly": 2,
        "keep_monthly": 1,
    }

    config = parse_config(data).backup

    assert (config.enabled, config.every_hours, config.keep_monthly) == (True, 12, 1)


@pytest.mark.parametrize("key", ["keep_daily", "keep_weekly", "keep_monthly"])
@pytest.mark.parametrize("value", [0, -1])
def test_a_keep_count_below_one_is_rejected_with_its_path(key: str, value: int) -> None:
    data = contract_defaults()
    data["backup"] = {key: value}

    assert f"backup.{key}" in issue_paths(data)


def test_the_max_age_cannot_be_shorter_than_the_interval() -> None:
    data = contract_defaults()
    data["backup"] = {"every_hours": 24, "max_age_hours": 12}

    assert "backup.max_age_hours" in issue_paths(data)


def test_a_max_age_equal_to_the_interval_is_accepted() -> None:
    data = contract_defaults()
    data["backup"] = {"every_hours": 24, "max_age_hours": 24}

    assert parse_config(data).backup.max_age_hours == 24


@pytest.mark.parametrize("key", ["every_hours", "max_age_hours"])
def test_a_non_positive_hour_count_is_rejected(key: str) -> None:
    data = contract_defaults()
    data["backup"] = {key: 0}

    assert f"backup.{key}" in issue_paths(data)


@pytest.mark.parametrize(
    "key", ["repository", "repo", "password", "restic_password", "restic_repository", "secret"]
)
def test_the_repository_address_and_password_never_live_in_the_config(key: str) -> None:
    data = contract_defaults()
    data["backup"] = {"enabled": True, key: "s3:example/bucket"}

    assert f"backup.{key}" in issue_paths(data)


def test_backup_does_not_change_the_model_spec() -> None:
    components = ("trend@1", "adjustment@1")
    files: dict[str, str | None] = {"calendar": "", "corporate_actions": ""}
    changed = contract_defaults()
    changed["backup"] = {"enabled": True, "keep_daily": 30}

    first, second = parse_config(contract_defaults()), parse_config(changed)

    assert model_spec_version(first, components) == model_spec_version(second, components)
    assert config_version(first, files) != config_version(second, files)


def test_evaluation_does_not_change_the_model_spec() -> None:
    components = ("trend@1", "adjustment@1")
    files: dict[str, str | None] = {"calendar": "", "corporate_actions": ""}
    changed = contract_defaults()
    changed["evaluation"] = {"revision_tolerance": 0.02}

    first, second = parse_config(contract_defaults()), parse_config(changed)

    assert model_spec_version(first, components) == model_spec_version(second, components)
    assert config_version(first, files) != config_version(second, files)


# --- monitoring: scorecard (US3, FR-019) -------------------------------------------------------


def test_scorecard_settings_have_the_defaults_of_the_plan() -> None:
    monitoring = parse_config(contract_defaults()).monitoring

    assert monitoring.scorecard_windows == (60, 120, 250)
    assert monitoring.scorecard_band == (0.05, 0.95)
    assert monitoring.min_effective_samples == 30
    assert (monitoring.disk_percent_max, monitoring.data_stale_sessions) == (80, 1)


def test_scorecard_settings_can_be_set() -> None:
    data = contract_defaults()
    data["monitoring"] = {
        "scorecard_windows": [20, 40],
        "scorecard_band": [0.1, 0.9],
        "min_effective_samples": 10,
    }

    monitoring = parse_config(data).monitoring

    assert monitoring.scorecard_windows == (20, 40)
    assert monitoring.scorecard_band == (0.1, 0.9)
    assert monitoring.min_effective_samples == 10


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("scorecard_windows", [60, 0]),
        ("scorecard_windows", [-5]),
        ("scorecard_windows", []),
        ("scorecard_band", [0.95, 0.05]),
        ("scorecard_band", [0.5, 0.5]),
        ("scorecard_band", [0.0, 0.9]),
        ("scorecard_band", [0.1, 1.0]),
        ("scorecard_band", [0.1]),
        ("min_effective_samples", 0),
        ("min_effective_samples", -3),
    ],
)
def test_bad_scorecard_settings_are_rejected_with_their_path(key: str, value: Any) -> None:
    data = contract_defaults()
    data["monitoring"] = {key: value}

    # Lỗi của một phần tử có đường dẫn dài hơn, ví dụ `monitoring.scorecard_windows.1`.
    assert any(path.startswith(f"monitoring.{key}") for path in issue_paths(data))


def test_scorecard_settings_do_not_change_the_model_spec() -> None:
    components = ("trend@1", "adjustment@1")
    files: dict[str, str | None] = {"calendar": "", "corporate_actions": ""}
    changed = contract_defaults()
    changed["monitoring"] = {"scorecard_windows": [30], "min_effective_samples": 5}

    first, second = parse_config(contract_defaults()), parse_config(changed)

    assert model_spec_version(first, components) == model_spec_version(second, components)
    assert config_version(first, files) != config_version(second, files)


# --- cấu hình dùng chung của nguồn API (US4, FR-020) -------------------------------------------


def test_the_shared_api_client_settings_have_defaults() -> None:
    settings = ApiClientConfig()

    assert settings.requests_per_minute == 30
    assert settings.timeout_seconds == 15.0
    assert settings.max_attempts == 3
    assert settings.backoff_base_seconds == 1.0


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("requests_per_minute", 0),
        ("requests_per_minute", -5),
        ("timeout_seconds", 0),
        ("timeout_seconds", -1.5),
        ("max_attempts", 0),
        ("backoff_base_seconds", 0),
        ("backoff_base_seconds", -2),
    ],
)
def test_non_positive_api_client_settings_are_rejected(key: str, value: float) -> None:
    with pytest.raises(ValidationError, match=key):
        ApiClientConfig.model_validate({key: value})


def test_the_shared_api_client_settings_have_no_credential_field() -> None:
    assert not [name for name in ApiClientConfig.model_fields if "key" in name or "secret" in name]
    with pytest.raises(ValidationError, match="api_key"):
        ApiClientConfig.model_validate({"api_key": "x"})


def test_no_api_key_appears_in_the_default_yaml() -> None:
    text = (Path(__file__).resolve().parents[2] / "config" / "default.yaml").read_text(
        encoding="utf-8"
    )

    assert "api_key" not in text.lower()


# --- explanation, delivery (US3, FR-012) ------------------------------------------------------


def test_explanation_defaults_to_three_same_direction_and_two_opposing_reasons() -> None:
    config = parse_config(contract_defaults())

    assert config.explanation.max_same_direction == 3
    assert config.explanation.max_opposing == 2


def test_delivery_language_defaults_to_vietnamese() -> None:
    assert parse_config(contract_defaults()).delivery.language == "vi"


def test_a_config_without_explanation_and_delivery_is_still_valid() -> None:
    data = contract_defaults()
    data.pop("explanation", None)
    data.pop("delivery", None)

    config = parse_config(data)

    assert (config.explanation.max_same_direction, config.explanation.max_opposing) == (3, 2)
    assert config.delivery.language == "vi"


def test_delivery_language_accepts_only_vi_or_en() -> None:
    data = contract_defaults()
    data["delivery"] = {"language": "en"}
    assert parse_config(data).delivery.language == "en"

    data["delivery"] = {"language": "fr"}
    assert "delivery.language" in issue_paths(data)


@pytest.mark.parametrize(
    ("key", "value"), [("max_same_direction", -1), ("max_opposing", -1), ("max_opposing", 1.5)]
)
def test_explanation_rejects_negative_counts(key: str, value: float) -> None:
    data = contract_defaults()
    data["explanation"] = {"max_same_direction": 3, "max_opposing": 2, key: value}

    assert f"explanation.{key}" in issue_paths(data)


def test_explanation_and_delivery_reject_unknown_keys() -> None:
    data = contract_defaults()
    data["explanation"] = {"max_same_direction": 3, "max_opposing": 2, "surprise": 1}
    data["delivery"] = {"language": "vi", "surprise": 1}

    paths = issue_paths(data)

    assert "explanation.surprise" in paths
    assert "delivery.surprise" in paths


def test_explanation_and_delivery_do_not_change_the_model_spec() -> None:
    components = ("trend@1", "adjustment@1")
    files: dict[str, str | None] = {"calendar": "", "corporate_actions": ""}
    changed = contract_defaults()
    changed["explanation"] = {"max_same_direction": 1, "max_opposing": 0}
    changed["delivery"] = {"language": "en"}

    first, second = parse_config(contract_defaults()), parse_config(changed)

    assert model_spec_version(first, components) == model_spec_version(second, components)
    assert config_version(first, files) != config_version(second, files)


# --- delivery.dashboard (US3, FR-015) ---------------------------------------------------------

DASHBOARD_DEFAULTS = {
    "session_hours": 12,
    "cookie_secure": True,
    "login_max_attempts": 5,
    "login_window_minutes": 10,
    "page_size": 50,
}


def test_the_dashboard_defaults() -> None:
    dashboard = parse_config(contract_defaults()).delivery.dashboard

    assert dashboard.model_dump() == DASHBOARD_DEFAULTS


def test_a_config_without_a_dashboard_section_uses_the_defaults() -> None:
    data = contract_defaults()
    data["delivery"] = {"language": "vi"}

    assert parse_config(data).delivery.dashboard.model_dump() == DASHBOARD_DEFAULTS


@pytest.mark.parametrize(
    "key", ["session_hours", "login_max_attempts", "login_window_minutes", "page_size"]
)
@pytest.mark.parametrize("value", [0, -1, 1.5])
def test_the_dashboard_rejects_values_that_are_not_positive_integers(
    key: str, value: float
) -> None:
    data = contract_defaults()
    data["delivery"] = {"language": "vi", "dashboard": {**DASHBOARD_DEFAULTS, key: value}}

    assert f"delivery.dashboard.{key}" in issue_paths(data)


def test_the_dashboard_rejects_unknown_keys() -> None:
    data = contract_defaults()
    data["delivery"] = {"language": "vi", "dashboard": {**DASHBOARD_DEFAULTS, "surprise": 1}}

    assert "delivery.dashboard.surprise" in issue_paths(data)


@pytest.mark.parametrize("key", ["password", "password_hash", "session_secret", "api_key_hash"])
def test_no_dashboard_key_can_hold_a_password_a_hash_or_a_signing_key(key: str) -> None:
    # Bí mật chỉ nằm trong biến môi trường của máy chủ, không nằm trong cấu hình.
    data = contract_defaults()
    data["delivery"] = {"language": "vi", "dashboard": {**DASHBOARD_DEFAULTS, key: "x"}}

    assert f"delivery.dashboard.{key}" in issue_paths(data)


def test_the_default_dashboard_has_no_secret_looking_key() -> None:
    keys = set(parse_config(contract_defaults()).delivery.dashboard.model_dump())

    assert not [key for key in keys if any(word in key for word in ("password", "hash", "secret"))]


def test_the_dashboard_does_not_change_the_model_spec() -> None:
    components = ("trend@1", "adjustment@1")
    files: dict[str, str | None] = {"calendar": "", "corporate_actions": ""}
    changed = contract_defaults()
    changed["delivery"] = {"language": "vi", "dashboard": {**DASHBOARD_DEFAULTS, "page_size": 10}}

    first, second = parse_config(contract_defaults()), parse_config(changed)

    assert model_spec_version(first, components) == model_spec_version(second, components)
    assert config_version(first, files) != config_version(second, files)


# --- quality.gate, data_source.refetch_sessions, reconcile (US4) -----------------------------

COMPONENTS = ("trend@1", "adjustment@1")
FILES: dict[str, str | None] = {"calendar": "", "corporate_actions": ""}


def assert_only_config_version_changes(changed: Data) -> None:
    first, second = parse_config(contract_defaults()), parse_config(changed)

    assert model_spec_version(first, COMPONENTS) == model_spec_version(second, COMPONENTS)
    assert config_version(first, FILES) != config_version(second, FILES)


def test_the_quality_gate_defaults() -> None:
    gate = parse_config(contract_defaults()).quality.gate

    assert gate.model_dump() == {
        "enabled": True,
        "lookback_sessions": 20,
        "max_error_issues": 0,
        "max_missing_rate": 0.10,
    }


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("lookback_sessions", 0),
        ("lookback_sessions", -1),
        ("max_error_issues", -1),
        ("max_missing_rate", -0.1),
        ("max_missing_rate", 1.5),
    ],
)
def test_bad_quality_gate_values_are_rejected_with_their_path(key: str, value: float) -> None:
    data = contract_defaults()
    data["quality"]["gate"][key] = value

    assert f"quality.gate.{key}" in issue_paths(data)


def test_an_unknown_quality_gate_key_is_rejected_with_its_path() -> None:
    data = contract_defaults()
    data["quality"]["gate"]["surprise"] = 1

    assert "quality.gate.surprise" in issue_paths(data)


def test_the_quality_gate_does_not_change_the_model_spec() -> None:
    changed = contract_defaults()
    changed["quality"]["gate"].update({"lookback_sessions": 10, "max_error_issues": 3})

    assert_only_config_version_changes(changed)


def test_refetch_sessions_defaults_to_five_and_rejects_less_than_one() -> None:
    assert parse_config(contract_defaults()).data_source.refetch_sessions == 5
    data = contract_defaults()
    data["data_source"]["refetch_sessions"] = 0

    assert "data_source.refetch_sessions" in issue_paths(data)


def test_a_fallback_equal_to_the_primary_source_is_rejected() -> None:
    data = contract_defaults()
    data["data_source"]["fallback"] = [data["data_source"]["primary"]]

    assert "data_source.fallback" in issue_paths(data)


def test_a_fallback_and_refetch_sessions_do_not_change_the_model_spec() -> None:
    changed = contract_defaults()
    changed["data_source"]["fallback"] = ["other_source"]
    changed["data_source"]["refetch_sessions"] = 9

    assert_only_config_version_changes(changed)


def test_reconcile_defaults() -> None:
    assert parse_config(contract_defaults()).reconcile.model_dump() == {
        "enabled": True,
        "window_sessions": 20,
        "close_rel_tol": 0.005,
        "volume_rel_tol": 0.05,
        "max_mismatch_rate": 0.02,
        "max_missing_rate": 0.05,
    }


@pytest.mark.parametrize("key", ["close_rel_tol", "volume_rel_tol", "max_mismatch_rate"])
@pytest.mark.parametrize("value", [-0.1, 0, 1.5])
def test_reconcile_thresholds_must_be_inside_zero_and_one(key: str, value: float) -> None:
    data = contract_defaults()
    data["reconcile"][key] = value

    assert f"reconcile.{key}" in issue_paths(data)


def test_reconcile_window_must_be_positive_and_keys_are_closed() -> None:
    data = contract_defaults()
    data["reconcile"]["window_sessions"] = 0
    data["reconcile"]["surprise"] = 1

    paths = issue_paths(data)

    assert "reconcile.window_sessions" in paths
    assert "reconcile.surprise" in paths


def test_reconcile_does_not_change_the_model_spec() -> None:
    changed = contract_defaults()
    changed["reconcile"]["close_rel_tol"] = 0.01

    assert_only_config_version_changes(changed)


# --- significance (US5, FR-028) ------------------------------------------------------------


def test_significance_defaults() -> None:
    assert parse_config(contract_defaults()).significance.model_dump() == {
        "alpha": 0.05,
        "correction": "holm",
        "min_occurrences": 30,
        "permutations": 2000,
    }


def test_a_config_without_significance_is_still_valid() -> None:
    data = contract_defaults()
    data.pop("significance", None)

    assert parse_config(data).significance.alpha == 0.05


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("alpha", 0),
        ("alpha", 1),
        ("alpha", -0.1),
        ("alpha", 1.5),
        ("correction", "bonferroni"),
        ("min_occurrences", 0),
        ("min_occurrences", -3),
        ("permutations", 0),
        ("permutations", -1),
    ],
)
def test_bad_significance_values_are_rejected_with_their_path(key: str, value: Any) -> None:
    data = contract_defaults()
    data["significance"] = {**data.get("significance", {}), key: value}

    assert f"significance.{key}" in issue_paths(data)


def test_an_unknown_significance_key_is_rejected_with_its_path() -> None:
    data = contract_defaults()
    data["significance"] = {**data.get("significance", {}), "surprise": 1}

    assert "significance.surprise" in issue_paths(data)


def test_significance_does_not_change_the_model_spec() -> None:
    changed = contract_defaults()
    changed["significance"] = {**changed.get("significance", {}), "alpha": 0.01}

    assert_only_config_version_changes(changed)


# --- champion_challenger (spec 003, US1) ---------------------------------------------------------


def test_champion_challenger_has_the_defaults_of_the_plan() -> None:
    expected = {
        "max_challengers": 3,
        "min_shadow_sessions": 60,
        "non_inferiority_margin": 0.0,
    }
    assert contract_defaults()["champion_challenger"] == expected
    assert parse_config(contract_defaults()).champion_challenger.model_dump() == expected


def test_a_config_without_champion_challenger_is_still_valid() -> None:
    data = contract_defaults()
    data.pop("champion_challenger", None)

    assert parse_config(data) == parse_config(contract_defaults())


def test_no_challenger_at_all_is_allowed() -> None:
    data = contract_defaults()
    data["champion_challenger"] = {"max_challengers": 0}

    assert parse_config(data).champion_challenger.max_challengers == 0


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("max_challengers", -1),
        ("min_shadow_sessions", 0),
        ("non_inferiority_margin", -0.001),
        ("surprise", 1),
    ],
)
def test_bad_champion_challenger_values_are_rejected_with_their_path(key: str, value: Any) -> None:
    data = contract_defaults()
    data["champion_challenger"] = {key: value}

    assert f"champion_challenger.{key}" in issue_paths(data)


# --- simulation (spec 004, US2) ------------------------------------------------------------------


def test_simulation_has_the_numbers_of_the_plan() -> None:
    found = parse_config(contract_defaults()).simulation

    assert (found.capital, found.target_weight) == (1_000_000_000, "equal")
    assert (found.rules.horizon, found.rules.hold_sessions) == ("h5", 5)
    assert (found.liquidity.share, found.liquidity.sessions) == (0.05, 20)
    risk = found.risk
    assert (risk.stop_atr, risk.atr_sessions, risk.take_profit_atr) == (2.0, 14, None)
    assert (risk.max_symbol_weight, risk.max_sector_weight) == (0.2, 0.4)
    filters = found.filters
    assert (filters.index_sessions, filters.breadth_sessions, filters.breadth_min) == (50, 5, 0.5)
    assert [(v.name, v.risk, v.index_filter, v.breadth_filter) for v in found.variants] == [
        ("main", True, False, False),
        ("no_risk", False, False, False),
        ("index_filter", True, True, False),
        ("index_breadth_filter", True, True, True),
    ]
    assert [(c.name, c.fee, c.slippage) for c in found.costs] == [
        ("low", 0.001, 0.0005),
        ("mid", 0.0015, 0.001),
        ("high", 0.0025, 0.002),
    ]


def test_a_config_without_simulation_is_still_valid() -> None:
    data = contract_defaults()
    data.pop("simulation")

    assert parse_config(data) == parse_config(contract_defaults())


@pytest.mark.parametrize(
    ("path", "value"),
    [
        ("simulation.capital", 0),
        ("simulation.target_weight", 1.01),
        ("simulation.target_weight", 0.0),
        ("simulation.risk.max_symbol_weight", 0.0),
        ("simulation.risk.max_sector_weight", 1.5),
        ("simulation.liquidity.share", 0.0),
        ("simulation.costs.0.fee", -0.001),
        ("simulation.costs.0.slippage", -0.001),
        ("simulation.surprise", 1),
        ("simulation.risk.surprise", 1),
    ],
)
def test_bad_simulation_values_are_rejected_with_their_path(path: str, value: Any) -> None:
    data = contract_defaults()
    set_key(data, path, value)

    assert any(found.startswith(path) for found in issue_paths(data))


def _two_costs(data: Data) -> None:
    data["simulation"]["costs"].pop()


def _no_mid_cost(data: Data) -> None:
    data["simulation"]["costs"][1]["name"] = "giua"


def _repeated_variant(data: Data) -> None:
    data["simulation"]["variants"][1]["name"] = "main"


def _no_main_variant(data: Data) -> None:
    data["simulation"]["variants"].pop(0)


def _main_with_a_filter(data: Data) -> None:
    data["simulation"]["variants"][0]["index_filter"] = True


@pytest.mark.parametrize(
    ("change", "path"),
    [
        (_two_costs, "simulation.costs"),
        (_no_mid_cost, "simulation.costs"),
        (_repeated_variant, "simulation.variants"),
        (_no_main_variant, "simulation.variants"),
        (_main_with_a_filter, "simulation.variants"),
    ],
)
def test_the_registered_main_configuration_is_always_present(
    change: Callable[[Data], None], path: str
) -> None:
    data = contract_defaults()
    change(data)

    assert issue_paths(data) == [path]


# --- monitoring.sequential, alerting.push (spec 003, US6) ----------------------------------------


def test_sequential_monitoring_and_push_have_the_defaults_of_the_plan() -> None:
    sequential = {"enabled": True, "arl0_sessions": 500, "trigger_safe_mode": False}
    push = {
        "enabled": False,
        "min_severity": "alert",
        "telegram": {"enabled": False},
        "email": {"enabled": False},
    }
    data = contract_defaults()
    assert data["monitoring"]["sequential"] == sequential
    assert data["alerting"] == {"push": push}

    config = parse_config(data)

    assert config.monitoring.sequential.model_dump() == sequential
    assert config.alerting.push.model_dump() == push


def test_a_config_without_sequential_and_alerting_is_still_valid() -> None:
    data = contract_defaults()
    data["monitoring"].pop("sequential", None)
    data.pop("alerting", None)

    assert parse_config(data) == parse_config(contract_defaults())


@pytest.mark.parametrize(
    ("path", "value"),
    [
        ("monitoring.sequential.arl0_sessions", 0),
        ("monitoring.sequential.trigger_safe_mode", "yes"),
        ("monitoring.sequential.surprise", 1),
        ("alerting.surprise", 1),
        ("alerting.push.min_severity", "loud"),
        ("alerting.push.surprise", 1),
        ("alerting.push.telegram.token", "x"),
        ("alerting.push.email.password", "x"),
    ],
)
def test_bad_sequential_and_push_values_are_rejected_with_their_path(path: str, value: Any) -> None:
    data = contract_defaults()
    *parents, last = path.split(".")
    target = data
    for part in parents:
        target = target.setdefault(part, {})
    target[last] = value

    assert path in issue_paths(data)


def test_sequential_and_push_do_not_change_the_model_spec() -> None:
    changed = contract_defaults()
    changed["monitoring"]["sequential"] = {"arl0_sessions": 200, "trigger_safe_mode": True}
    changed["alerting"] = {"push": {"enabled": True, "telegram": {"enabled": True}}}

    assert_only_config_version_changes(changed)


# --- learning, drift, safe mode (US6) -----------------------------------------------------------


def test_learning_drift_and_safe_mode_have_the_defaults_of_the_plan() -> None:
    config = parse_config(contract_defaults())

    assert config.learning.model_dump() == {
        "enabled": False,
        "refit_every": 20,
        "auto_apply": False,
        "approval_reminder_sessions": 5,
        "min_samples": 250,
        "min_effective_samples": 30,
        "shrinkage": 0.5,
        "weight_bounds": (0.02, 0.6),
        "max_weight_delta": 0.10,
        "noninferiority_window": 60,
        "noninferiority_margin": 0.005,
        "calibration": {"method": "bias_temperature", "min_samples": 500},
    }
    assert config.monitoring.drift.model_dump() == {
        "window": 60,
        "quantile": 0.99,
        "consecutive_sessions": 5,
        "revision_lookback": 5,
    }
    assert config.monitoring.safe_mode.model_dump() == {
        "enabled": True,
        "fallback": "previous_state",
    }


def test_an_old_config_without_the_learning_sections_is_still_valid() -> None:
    data = contract_defaults()
    data.pop("learning", None)
    data["monitoring"].pop("drift", None)
    data["monitoring"].pop("safe_mode", None)

    config = parse_config(data)

    assert not config.learning.enabled
    assert config == parse_config(contract_defaults())


@pytest.mark.parametrize(
    ("path", "value"),
    [
        ("learning.shrinkage", -0.1),
        ("learning.shrinkage", 1.1),
        ("learning.weight_bounds", [0.6, 0.02]),
        ("learning.weight_bounds", [-0.1, 0.5]),
        ("learning.refit_every", 0),
        ("learning.min_samples", -1),
        ("learning.max_weight_delta", -0.1),
        ("learning.noninferiority_margin", -0.001),
        ("learning.surprise", 1),
        ("learning.calibration.method", "isotonic"),
        ("learning.calibration.min_samples", -5),
        ("monitoring.drift.quantile", 1.0),
        ("monitoring.drift.window", -60),
        ("monitoring.drift.surprise", 1),
        ("monitoring.safe_mode.fallback", "whatever"),
        ("monitoring.safe_mode.surprise", 1),
    ],
)
def test_bad_learning_values_are_rejected_with_their_path(path: str, value: Any) -> None:
    data = contract_defaults()
    *parents, last = path.split(".")
    target = data
    for part in parents:
        target = target.setdefault(part, {})
    target[last] = value

    assert any(found.startswith(path) for found in issue_paths(data))
