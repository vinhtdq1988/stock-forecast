"""Khi nào bật safe mode (FR-037, tiêu chí 7). Hàm thuần."""

from datetime import UTC, date, datetime

from stock_analysis.config.loader import load_config
from stock_analysis.config.schema import AppConfig, LearningConfig, MonitoringConfig, SafeModeConfig
from stock_analysis.core.learned import SafeModeEvent
from stock_analysis.pipeline.safe_mode import safe_mode_enabled, should_enter, trigger_keys
from tests.helpers.pipeline_world import ROOT

DAY = date(2024, 6, 3)
AT = datetime(2024, 6, 10, tzinfo=UTC)
EVERY_INDICATOR = {
    "feature:ret_1": DAY,
    "feature:volume_ratio": DAY,
    "signal:trend:h5": date(2024, 6, 4),
}


def test_one_drift_indicator_does_not_trigger() -> None:
    assert trigger_keys(revisions=[], persistent={"feature:ret_1": DAY}, anomalies=[]) == ()


def test_every_drift_indicator_together_does_not_trigger() -> None:
    assert trigger_keys(revisions=[], persistent=EVERY_INDICATOR, anomalies=[]) == ()


def test_an_abnormal_forecast_alone_does_not_trigger() -> None:
    assert trigger_keys(revisions=[], persistent={}, anomalies=["forecast:h5"]) == ()
    # Chuỗi vượt ngưỡng của chính số đo dự báo không phải là drift đầu vào.
    only_forecast = {"forecast:h5": DAY}
    assert trigger_keys(revisions=[], persistent=only_forecast, anomalies=["forecast:h5"]) == ()


def test_lasting_drift_with_an_abnormal_forecast_triggers() -> None:
    found = trigger_keys(revisions=[], persistent=EVERY_INDICATOR, anomalies=["forecast:h5"])

    assert found == ("drift_anomaly:2024-06-03", "drift_anomaly:2024-06-04")


def test_a_revised_price_triggers() -> None:
    key = "data_revised:FPT:2024-06-03:2024-06-10T00:00:00+00:00"

    assert trigger_keys(revisions=[key], persistent={}, anomalies=[]) == (key,)


def event(kind: str) -> SafeModeEvent:
    return SafeModeEvent.model_validate(
        {"kind": kind, "actor": "x", "reason": "x", "effective_from": DAY, "at": AT}
    )


def test_only_new_keys_enter_and_only_once() -> None:
    assert should_enter(["b"], seen={"a"}, events=[], enabled=True)
    assert not should_enter(["a"], seen={"a"}, events=[event("enter"), event("exit")], enabled=True)
    assert should_enter(["b"], seen={"a"}, events=[event("enter"), event("exit")], enabled=True)
    assert not should_enter(["b"], seen={"a"}, events=[event("enter")], enabled=True)
    assert not should_enter(["b"], seen=set(), events=[], enabled=False)
    assert not should_enter([], seen=set(), events=[], enabled=True)


def test_safe_mode_needs_learning_and_its_own_switch() -> None:
    default_config = load_config(None, base_dir=ROOT, env={})

    def config(learning: bool, safe: bool) -> AppConfig:
        return default_config.model_copy(
            update={
                "learning": LearningConfig(enabled=learning),
                "monitoring": MonitoringConfig(safe_mode=SafeModeConfig(enabled=safe)),
            }
        )

    assert safe_mode_enabled(config(True, True))
    assert not safe_mode_enabled(config(True, False))
    assert not safe_mode_enabled(config(False, True))
