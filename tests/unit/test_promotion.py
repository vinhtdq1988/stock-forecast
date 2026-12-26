"""Bốn điều kiện của cổng promotion (spec 003, US1, tiêu chí 4, 7, 8, 9 và 10)."""

from collections.abc import Iterator
from datetime import date
from pathlib import Path
from typing import Any

import pytest

from stock_analysis.adapters.storage.sqlite.repository import SqliteRepository
from stock_analysis.core.challenger import ChallengerEvent, Promotion
from stock_analysis.core.errors import ConfigError
from stock_analysis.core.learned import LearnedParams, LearnedState, SafeModeEvent
from stock_analysis.pipeline.promotion import Assessment, assess
from tests.helpers.challenger_world import sessions
from tests.helpers.ml_world import model
from tests.helpers.promotion_world import (
    EXPERIMENT,
    OVERLAY,
    THRESHOLDS,
    backtest_run,
    fill_ready,
    horizon,
)
from tests.helpers.report_world import SESSION, config, open_repository
from tests.helpers.scorecard_rows import NOW, RUN

CHAMPION = "specCHAMPION"
SPEC = "specUNGVIEN1"


@pytest.fixture
def repository(tmp_path: Path) -> Iterator[SqliteRepository]:
    found = open_repository(tmp_path)
    yield found
    found.close()


def check(repository: SqliteRepository, **changes: Any) -> Assessment:
    values: dict[str, Any] = {
        "champion_spec": CHAMPION,
        "computed_spec": SPEC,
        "config": config(),
        "session": SESSION,
        "confirm": True,
        "note": "tốt hơn",
    }
    return assess(repository, SPEC, **(values | changes))


def failed(found: Assessment) -> list[str]:
    assert [item.name for item in found.conditions] == ["backtest", "shadow", "alerts", "approver"]
    return [item.name for item in found.conditions if not item.passed]


def ready(repository: SqliteRepository, **changes: Any) -> None:
    fill_ready(repository, champion=CHAMPION, spec=SPEC, **changes)


def test_a_challenger_with_all_the_evidence_passes(repository: SqliteRepository) -> None:
    ready(repository)

    found = check(repository)

    assert failed(found) == []
    assert found.passed


@pytest.mark.parametrize(
    ("horizons", "passed"),
    [
        ({"h5": horizon(0.02, 0.0001), "h20": horizon(-0.01, 0.9)}, True),
        ({"h5": horizon(0.02, 0.0001), "h20": horizon(-0.011, 0.9)}, False),
        # Ngưỡng là 0,05 / (1 biến thể × 2 khung) = 0,025.
        ({"h5": horizon(0.02, 0.026), "h20": horizon(0.02, 0.026)}, False),
        ({"h5": horizon(0.02, 0.024), "h20": horizon(0.02, 0.9)}, True),
        ({"h5": horizon(0.02, 0.0001)}, False),
        # Cần ít nhất 20 / 0,025 = 800 mẫu.
        ({"h5": horizon(0.02, 0.01, samples=799), "h20": horizon(0.0, 0.4)}, False),
    ],
)
def test_the_backtest_needs_one_clear_win_and_no_clear_loss(
    repository: SqliteRepository, horizons: dict[str, Any], passed: bool
) -> None:
    ready(repository, run=backtest_run(SPEC, CHAMPION, horizons))

    assert failed(check(repository)) == ([] if passed else ["backtest"])


def test_variants_tried_after_the_backtest_tighten_the_threshold(
    repository: SqliteRepository,
) -> None:
    found = {"h5": horizon(0.02, 0.02), "h20": horizon(0.0, 0.4)}
    ready(repository, run=backtest_run(SPEC, CHAMPION, found))
    assert failed(check(repository)) == []

    repository.save_backtest_run(backtest_run("specKHAC", CHAMPION, config_of=SPEC))

    assert failed(check(repository)) == ["backtest"]


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        ({"code": "abc123-dirty"}, "chưa commit"),
        ({"champion": "specCU"}, "specCU"),
        ({"windows": ("W2",)}, "vùng dữ liệu"),
    ],
)
def test_evidence_that_cannot_be_trusted_is_refused_with_the_reason(
    repository: SqliteRepository, change: dict[str, Any], reason: str
) -> None:
    evidence: dict[str, Any] = {"champion": CHAMPION} | change
    ready(repository, run=backtest_run(SPEC, **evidence))

    found = check(repository)

    assert failed(found) == ["backtest"]
    assert reason in found.conditions[0].detail


def test_shadow_counts_each_horizon_and_only_sessions_scored_for_both(
    repository: SqliteRepository,
) -> None:
    days = sessions()
    # Mỗi khung mất N phiên cuối vì chưa đáo hạn, và 10 phiên đầu vì challenger lỗi.
    ready(
        repository,
        skip=frozenset(days[:10]),
        thresholds=THRESHOLDS | {"champion_challenger.min_shadow_sessions": len(days) - 25},
    )

    found = check(repository)

    values = found.conditions[1].values["horizons"]
    assert values["h5"]["sessions"] == len(days) - 10 - 5
    assert values["h20"]["sessions"] == len(days) - 10 - 20
    assert failed(found) == ["shadow"]
    assert "h20" in found.conditions[1].detail


def test_a_challenger_without_shadow_sessions_is_refused_not_an_error(
    repository: SqliteRepository,
) -> None:
    ready(repository, skip=frozenset(sessions()))

    assert failed(check(repository)) == ["shadow"]


def test_the_lower_bound_of_shadow_must_reach_the_margin(repository: SqliteRepository) -> None:
    ready(repository, thresholds=THRESHOLDS | {"champion_challenger.non_inferiority_margin": 0.0})
    assert failed(check(repository)) == []

    # Đổi vai: champion luôn đúng, challenger thì không.
    swapped = check(repository, champion_spec=SPEC)
    assert "shadow" in failed(swapped)


def test_the_long_horizon_only_confirms_that_nothing_is_broken(
    repository: SqliteRepository,
) -> None:
    ready(repository)

    assert "không hỏng" in check(repository).conditions[1].detail


def test_a_new_champion_restarts_the_shadow_count(repository: SqliteRepository) -> None:
    ready(repository)
    late = sessions()[-10]
    experiment = repository.get_experiment(EXPERIMENT)
    assert experiment is not None
    repository.save_promotion(
        Promotion(
            old_spec="specCU",
            new_spec=CHAMPION,
            experiment_id=EXPERIMENT,
            overlay=OVERLAY,
            conditions=(),
            approver="vinh",
            note="trước đó",
            at=NOW,
            effective_from=late,
        ),
        experiment,
        ChallengerEvent(
            model_spec_version=SPEC, experiment_id=EXPERIMENT, kind="opened", actor="vinh", at=NOW
        ),
    )

    found = check(repository)

    assert failed(found) == ["shadow"]
    assert found.conditions[1].values["horizons"]["h5"]["sessions"] == 5


ML_OVERLAY: dict[str, Any] = {
    "analyzers": [{"id": "ml_trend", "enabled": True, "weight": 1.0}],
    "learning": {"enabled": True},
}


def save_state(repository: SqliteRepository, state_id: str, *, with_model: bool) -> None:
    """Một trạng thái học của challenger, có hoặc không có mô hình `ml_trend` ở mọi khung."""
    params = LearnedParams(weights={"ml_trend": 1.0}, ml_trend=model() if with_model else None)
    repository.save_learned_state(
        LearnedState(
            state_id=state_id,
            model_spec_version=SPEC,
            cutoff=date(2024, 3, 1),
            params={"h5": params, "h20": params},
            data_fingerprint=state_id,
            n_samples=1,
            run_id=RUN,
            code_version="abc123",
            created_at=NOW,
        ),
        [],
    )


def test_a_learned_challenger_counts_no_session_before_its_first_model(
    repository: SqliteRepository,
) -> None:
    days = sessions()
    ready(repository, overlay=ML_OVERLAY)

    found = check(repository)

    assert failed(found) == ["shadow"]
    assert {item["sessions"] for item in found.conditions[1].values["horizons"].values()} == {0}
    assert "mô hình" in found.conditions[1].detail
    assert days


def test_shadow_starts_at_the_first_forecast_made_with_an_approved_model(
    repository: SqliteRepository,
) -> None:
    days = sessions()
    # 10 phiên đầu chưa có gì, 5 phiên sau dùng bản chỉ có trọng số, rồi mới có mô hình.
    learned = dict.fromkeys(days[10:15], "chi-trong-so") | dict.fromkeys(days[15:], "co-mo-hinh")
    ready(repository, overlay=ML_OVERLAY, learned=learned)
    save_state(repository, "chi-trong-so", with_model=False)
    save_state(repository, "co-mo-hinh", with_model=True)

    values = check(repository).conditions[1].values["horizons"]

    assert values["h5"]["sessions"] == len(days) - 15 - 5
    assert values["h20"]["sessions"] == len(days) - 15 - 20


def test_only_alert_level_alerts_block(repository: SqliteRepository) -> None:
    ready(repository)
    repository.raise_alert("drift", "h5", "lệch", at=NOW)
    repository.raise_alert("extra_data_missing", "x", "thiếu", at=NOW)
    assert failed(check(repository)) == []

    alert = repository.raise_alert("degradation", "h5", "kém đi", at=NOW)
    assert failed(check(repository)) == ["alerts"]

    repository.acknowledge(alert.alert_id or 0, at=NOW)
    assert failed(check(repository)) == []


@pytest.mark.parametrize("change", [{"confirm": False}, {"note": ""}, {"note": "  "}])
def test_a_person_must_confirm_and_say_why(
    repository: SqliteRepository, change: dict[str, Any]
) -> None:
    ready(repository)

    assert failed(check(repository, **change)) == ["approver"]


def test_safe_mode_always_refuses(repository: SqliteRepository) -> None:
    ready(repository)
    repository.save_safe_mode_event(
        SafeModeEvent(kind="enter", actor="monitor", reason="lệch", effective_from=SESSION, at=NOW)
    )

    found = check(repository)

    assert failed(found) == []
    assert not found.passed
    assert "safe mode" in found.blockers[0]


def test_a_model_that_no_longer_matches_its_registration_is_refused(
    repository: SqliteRepository,
) -> None:
    ready(repository)

    found = check(repository, computed_spec="specDALECH")

    assert not found.passed
    assert "specDALECH" in found.blockers[0]


def test_an_unknown_or_closed_challenger_is_a_usage_error(repository: SqliteRepository) -> None:
    with pytest.raises(ConfigError, match="Không có challenger"):
        check(repository)


def test_a_promotion_still_waiting_to_take_effect_blocks_the_next_one(
    repository: SqliteRepository,
) -> None:
    ready(repository)

    earlier = check(repository, session=date(2024, 6, 27))
    assert earlier.passed
    experiment = repository.get_experiment(EXPERIMENT)
    assert experiment is not None
    repository.save_promotion(
        Promotion(
            old_spec=CHAMPION,
            new_spec="specMOI",
            experiment_id=EXPERIMENT,
            overlay=OVERLAY,
            conditions=(),
            approver="vinh",
            note="chờ",
            at=NOW,
            effective_from=SESSION,
        ),
        experiment,
        ChallengerEvent(
            model_spec_version=SPEC, experiment_id=EXPERIMENT, kind="opened", actor="vinh", at=NOW
        ),
    )

    found = check(repository, session=date(2024, 6, 27))

    assert not found.passed
    assert "specMOI" in found.blockers[0]
