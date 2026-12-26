"""Lưu kết quả chấm điểm: chỉ thêm, chạy lại không trùng, chấm lại có liên kết về bản cũ."""

import sqlite3
from datetime import date, timedelta
from typing import Any

import pytest

from stock_analysis.adapters.storage.sqlite.repository import SqliteRepository
from stock_analysis.core.models import (
    BaselineOutcome,
    Forecast,
    ForecastOutcome,
    OutcomeBatch,
    SignalOutcome,
)
from tests.contract.test_repository_forecasts import (
    NOW,
    prepare,
    run_of,
    save,
    save_challenger_copy,
)

TARGET = date(2024, 7, 5)


def batch(
    forecast: Forecast,
    outcome_id: str,
    *,
    status: str = "ok",
    supersedes: str | None = None,
    forecast_id: str | None = None,
    signals: bool = True,
    **changes: Any,
) -> OutcomeBatch:
    """Kết quả của `forecast`, kèm một tín hiệu và hai baseline."""
    outcome = ForecastOutcome.model_validate(
        {
            "outcome_id": outcome_id,
            "forecast_id": forecast_id or forecast.forecast_id,
            "status": status,
            "target_date": TARGET,
            "period_return": 0.03,
            "thr": 0.02,
            "actual": "UP",
            "hit": True,
            "directional_hit": True,
            "brier": 0.2,
            "supersedes": supersedes,
            "data_snapshot": {"data_fingerprint": "abc", "events": []},
            "run_id": run_of("evaluate"),
            "code_version": "abc123",
            "evaluated_at": NOW + timedelta(days=10),
            **changes,
        }
    )
    signal = SignalOutcome(
        signal_id=forecast.signals_ref[0],
        analyzer_id="trend",
        direction=1,
        hit=True,
        directional_hit=True,
        brier=0.25,
        informative=True,
    )
    baselines = (
        BaselineOutcome(
            baseline="majority",
            predicted_label="UP",
            p_up=1.0,
            p_side=0.0,
            p_down=0.0,
            hit=1.0,
            directional_hit=1.0,
            brier=0.0,
        ),
        BaselineOutcome(
            baseline="random",
            p_up=0.5,
            p_side=0.25,
            p_down=0.25,
            hit=0.5,
            directional_hit=0.5,
            brier=0.375,
        ),
    )
    return OutcomeBatch(
        outcome=outcome,
        signals=(signal,) if signals else (),
        baselines=baselines,
    )


def count(repository: SqliteRepository, table: str) -> int:
    # `table` là hằng số trong test, không lấy từ dữ liệu vào.
    return int(repository.connection.execute(f"SELECT count(*) FROM {table}").fetchone()[0])


def ids(repository: SqliteRepository, view: str) -> list[str]:
    rows = repository.connection.execute(f"SELECT outcome_id FROM {view} ORDER BY outcome_id")
    return [row[0] for row in rows]


@pytest.fixture
def forecast(repository: SqliteRepository) -> Forecast:
    prepare(repository)
    return save(repository, "1")


# --- T023: chặn sửa, xóa, ghi đè; index và trigger ---


def test_a_saved_outcome_is_read_back_unchanged(
    repository: SqliteRepository, forecast: Forecast
) -> None:
    saved = batch(forecast, "o-1")

    repository.save_outcomes([saved])

    [loaded] = repository.load_outcomes(forecast_id="forecast-1")
    assert loaded == saved.outcome
    assert repository.load_signal_outcomes("o-1") == list(saved.signals)
    assert sorted(repository.load_baseline_outcomes("o-1"), key=lambda b: b.baseline) == sorted(
        saved.baselines, key=lambda b: b.baseline
    )


@pytest.mark.parametrize("table", ["forecast_outcomes", "signal_outcomes", "baseline_outcomes"])
@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE {table} SET rowid = rowid",
        "DELETE FROM {table}",
        "INSERT OR REPLACE INTO {table} SELECT * FROM {table}",
    ],
)
def test_nothing_can_be_changed_or_deleted(
    repository: SqliteRepository, forecast: Forecast, table: str, statement: str
) -> None:
    repository.save_outcomes([batch(forecast, "o-1")])

    with pytest.raises(sqlite3.DatabaseError, match="không được"):
        repository.connection.execute(statement.format(table=table))


def test_a_second_root_row_for_the_same_forecast_is_refused(
    repository: SqliteRepository, forecast: Forecast
) -> None:
    repository.save_outcomes([batch(forecast, "o-1")])

    with pytest.raises(sqlite3.DatabaseError):
        repository.save_outcomes([batch(forecast, "o-2")])

    assert ids(repository, "current_outcomes") == ["o-1"]


def test_a_second_root_row_cannot_replace_the_first_either(
    repository: SqliteRepository, forecast: Forecast
) -> None:
    repository.save_outcomes([batch(forecast, "o-1")])

    with pytest.raises(sqlite3.DatabaseError):
        repository.connection.execute(
            "INSERT OR REPLACE INTO forecast_outcomes "
            "(outcome_id, forecast_id, status, data_snapshot, run_id, code_version, "
            "code_dirty, evaluated_at) VALUES "
            "('o-2', 'forecast-1', 'ok', '{}', 'r', 'v', 0, '2024-07-10T00:00:00+00:00')"
        )

    assert count(repository, "forecast_outcomes") == 1


def test_a_row_can_be_replaced_only_once(repository: SqliteRepository, forecast: Forecast) -> None:
    repository.save_outcomes([batch(forecast, "o-1")])
    repository.save_outcomes([batch(forecast, "o-2", supersedes="o-1", hit=False)])

    with pytest.raises(sqlite3.DatabaseError):
        repository.save_outcomes([batch(forecast, "o-3", supersedes="o-1")])

    assert count(repository, "forecast_outcomes") == 2
    # Dòng thay thế lại có thể bị thay thế tiếp: chuỗi chấm lại.
    repository.save_outcomes([batch(forecast, "o-3", supersedes="o-2")])
    assert ids(repository, "current_outcomes") == ["o-3"]


def test_the_replacement_must_belong_to_the_same_forecast(
    repository: SqliteRepository, forecast: Forecast
) -> None:
    other = save(repository, "2")
    repository.save_outcomes([batch(forecast, "o-1")])

    with pytest.raises(sqlite3.DatabaseError, match="cùng dự báo"):
        repository.save_outcomes([batch(other, "o-2", supersedes="o-1")])

    assert count(repository, "forecast_outcomes") == 1


def test_an_outcome_of_an_unknown_forecast_is_refused(
    repository: SqliteRepository, forecast: Forecast
) -> None:
    with pytest.raises(sqlite3.DatabaseError):
        repository.save_outcomes([batch(forecast, "o-1", forecast_id="forecast-ghost")])


def test_an_outcome_without_an_id_is_refused(
    repository: SqliteRepository, forecast: Forecast
) -> None:
    full = batch(forecast, "o-1")
    without = full.model_copy(
        update={"outcome": full.outcome.model_copy(update={"outcome_id": None})}
    )

    with pytest.raises(ValueError, match="outcome_id"):
        repository.save_outcomes([without])


# --- T024: view ---


def test_current_outcomes_drops_the_rows_that_were_replaced(
    repository: SqliteRepository, forecast: Forecast
) -> None:
    repository.save_outcomes([batch(forecast, "o-1")])
    repository.save_outcomes([batch(forecast, "o-2", supersedes="o-1", hit=False)])

    assert ids(repository, "current_outcomes") == ["o-2"]
    assert [o.outcome_id for o in repository.load_outcomes()] == ["o-2"]
    assert [o.outcome_id for o in repository.load_outcomes(history=True)] == ["o-1", "o-2"]
    [new] = repository.load_outcomes(forecast_id="forecast-1")
    assert (new.supersedes, new.hit) == ("o-1", False)


def test_scoring_outcomes_keeps_only_ok_rows(
    repository: SqliteRepository, forecast: Forecast
) -> None:
    suspect = save(repository, "sus", created_at=NOW + timedelta(minutes=1), spec="spec00000002")
    repository.save_outcomes(
        [
            batch(forecast, "o-ok"),
            batch(suspect, "o-suspect", status="suspect", reason="giá bị sửa"),
        ]
    )

    assert ids(repository, "current_outcomes") == ["o-ok", "o-suspect"]
    assert ids(repository, "scoring_outcomes") == ["o-ok"]
    assert [o.outcome_id for o in repository.load_outcomes(scoring_only=True)] == ["o-ok"]


def test_scoring_outcomes_returns_only_the_first_real_forecast_of_a_key(
    repository: SqliteRepository, forecast: Forecast
) -> None:
    second = save(repository, "2", created_at=NOW + timedelta(hours=1))
    third = save(repository, "3", created_at=NOW + timedelta(hours=2))
    repository.save_outcomes([batch(forecast, "o-1"), batch(second, "o-2"), batch(third, "o-3")])

    assert ids(repository, "current_outcomes") == ["o-1", "o-2", "o-3"]
    assert ids(repository, "scoring_outcomes") == ["o-1"]


def test_a_replaced_row_that_is_no_longer_ok_leaves_the_main_statistics(
    repository: SqliteRepository, forecast: Forecast
) -> None:
    repository.save_outcomes([batch(forecast, "o-1")])
    repository.save_outcomes(
        [batch(forecast, "o-2", supersedes="o-1", status="suspect", reason="giá bị sửa")]
    )

    assert ids(repository, "scoring_outcomes") == []


def test_a_non_live_forecast_is_never_in_the_main_statistics(
    repository: SqliteRepository, forecast: Forecast
) -> None:
    replay = save(repository, "replay", live=False)
    repository.save_outcomes([batch(replay, "o-replay")])

    assert ids(repository, "current_outcomes") == ["o-replay"]
    assert ids(repository, "scoring_outcomes") == []


def test_forecasts_without_outcome_lists_only_the_unscored_ones(
    repository: SqliteRepository, forecast: Forecast
) -> None:
    second = save(repository, "2", created_at=NOW + timedelta(hours=1))
    assert [f.forecast_id for f in repository.forecasts_without_outcome()] == [
        "forecast-1",
        "forecast-2",
    ]

    repository.save_outcomes([batch(forecast, "o-1")])

    assert [f.forecast_id for f in repository.forecasts_without_outcome()] == [second.forecast_id]
    assert repository.forecasts_without_outcome(symbol="VCB") == []
    # Dòng `unevaluable` cũng là đã có kết quả.
    repository.save_outcomes([batch(second, "o-2", status="unevaluable", reason="tạm ngừng")])
    assert repository.forecasts_without_outcome() == []


def test_reading_outcomes_returns_only_the_champion_by_default(
    repository: SqliteRepository, forecast: Forecast
) -> None:
    challenger = save_challenger_copy(repository, forecast)
    waiting = repository.forecasts_without_outcome
    assert waiting() == [forecast]
    assert waiting(role="challenger") == [challenger]
    assert len(waiting(role=None)) == 2

    repository.save_outcomes([batch(forecast, "o-1"), batch(challenger, "o-2")])

    def found(**options: Any) -> list[str | None]:
        return [item.outcome_id for item in repository.load_outcomes(**options)]

    for options in ({}, {"scoring_only": True}, {"history": True}):
        assert found(**options) == ["o-1"]
        assert found(**options, role="challenger") == ["o-2"]
        assert sorted(str(name) for name in found(**options, role=None)) == ["o-1", "o-2"]
    assert found(forecast_id="forecast-challenger") == []
    assert [row.outcome.outcome_id for row in repository.scoring_rows()] == ["o-1"]
    [row] = repository.scoring_rows(role="challenger")
    assert (row.outcome.outcome_id, row.forecast.experiment_id) == ("o-2", "e1")
    spec = forecast.model_spec_version
    assert len(repository.scoring_rows(model_spec_version=spec)) == 1
    assert len(repository.scoring_rows(model_spec_version=spec, role=None)) == 2


# --- T025: ghi cả bộ trong một transaction ---


def test_a_failure_in_the_middle_keeps_nothing(
    repository: SqliteRepository, forecast: Forecast
) -> None:
    second = save(repository, "2", created_at=NOW + timedelta(hours=1))
    good = batch(second, "o-good")
    broken = batch(forecast, "o-1", supersedes="o-missing")

    with pytest.raises(sqlite3.DatabaseError):
        repository.save_outcomes([good, broken])

    assert count(repository, "forecast_outcomes") == 0
    assert count(repository, "signal_outcomes") == 0
    assert count(repository, "baseline_outcomes") == 0


def test_a_batch_is_written_with_its_signals_and_baselines(
    repository: SqliteRepository, forecast: Forecast
) -> None:
    repository.save_outcomes([batch(forecast, "o-1")])

    assert count(repository, "forecast_outcomes") == 1
    assert count(repository, "signal_outcomes") == 1
    assert count(repository, "baseline_outcomes") == 2
    [random] = [b for b in repository.load_baseline_outcomes("o-1") if b.baseline == "random"]
    assert random.predicted_label is None
    assert random.hit == 0.5
