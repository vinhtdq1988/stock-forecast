"""Lưu tín hiệu và dự báo: chỉ thêm, không sửa, không xóa (F2.03)."""

import sqlite3
import uuid
from datetime import UTC, date, datetime, timedelta

import pandas as pd
import pytest

from stock_analysis.adapters.storage.sqlite.repository import SqliteRepository
from stock_analysis.core.bar_merge import merge_bars
from stock_analysis.core.fingerprint import data_fingerprint
from stock_analysis.core.models import (
    REGIMES,
    ConfigVersion,
    Experiment,
    Forecast,
    Instrument,
    LabelRule,
    RawFile,
    Reason,
    RunRecord,
    Signal,
)
from tests.helpers.analysis import price_table
from tests.helpers.bars import rising

AS_OF = date(2024, 6, 28)
NOW = datetime(2024, 6, 28, 15, 0, tzinfo=UTC)


def run_of(name: str) -> str:
    """Mã lần chạy cố định theo tên."""
    return str(uuid.uuid5(uuid.NAMESPACE_URL, name))


def raw_file(file_id: str, fetched_at: datetime) -> RawFile:
    return RawFile(
        file_id=file_id,
        source="csv_cafef",
        dataset="raw",
        file_date=AS_OF,
        sha256=file_id[-1] * 64,
        path=f"{file_id}.zip",
        size_bytes=1,
        fetched_at=fetched_at,
        origin="manual",
    )


def prepare(repository: SqliteRepository) -> None:
    repository.save_instruments([Instrument(symbol="MBB", exchange="HOSE", sector="bank")])
    repository.save_config_version(
        ConfigVersion(
            config_version="cfg000000001",
            model_spec_version="spec00000001",
            snapshot={"a": 1},
            first_seen_at=NOW,
        )
    )
    repository.save_raw_file(raw_file("csv_cafef:raw:1", NOW - timedelta(hours=1)))
    repository.save_raw_file(raw_file("csv_cafef:raw:2", NOW + timedelta(hours=1)))


def save(
    repository: SqliteRepository,
    name: str,
    *,
    created_at: datetime = NOW,
    live: bool = True,
    spec: str = "spec00000001",
) -> Forecast:
    """Một tín hiệu và một dự báo h5 của một lần chạy `name`."""
    signal = Signal(
        symbol="MBB",
        as_of_date=AS_OF,
        analyzer_id="trend",
        analyzer_version="1",
        horizon="h5",
        direction=1,
        strength=0.5,
        confidence=0.5,
        rationale=(Reason(code="TEST", text="lý do", values={"x": 1.5}),),
        metadata={"adx": 30.0, "key_levels": {"supports": [9.0], "resistances": []}},
        signal_id=f"signal-{name}",
    )
    forecast = Forecast(
        symbol="MBB",
        as_of_date=AS_OF,
        horizon="h5",
        p_up=0.5,
        p_side=0.3,
        p_down=0.2,
        label="UP",
        uncertain=True,
        confidence=0.4,
        agreement=1.0,
        aggregator_id="weighted_vote",
        label_rule=LabelRule(method="atr", horizon_sessions=5, thr=0.02),
        ref_close=20_000.0,
        data_cutoff=AS_OF,
        forecast_id=f"forecast-{name}",
        run_id=run_of(name),
        signals_ref=(f"signal-{name}",),
        model_spec_version=spec,
        config_version="cfg000000001",
        code_version="abc123",
        input_hash="f" * 64,
        raw_files_until=NOW,
        created_at=created_at,
        live_eligible=live,
    )
    repository.save_run(
        RunRecord(
            run_id=run_of(name),
            step="analyze",
            symbol="MBB",
            target_session=AS_OF,
            trigger="manual",
            status="ok",
            started_at=created_at,
        )
    )
    repository.save_forecasts(run_of(name), [signal], [forecast])
    return forecast


def test_a_saved_forecast_is_read_back_unchanged(repository: SqliteRepository) -> None:
    prepare(repository)
    saved = save(repository, "1")

    [loaded] = repository.load_forecasts(forecast_id="forecast-1")

    assert loaded == saved


def test_the_learning_fields_are_saved_and_read_back(repository: SqliteRepository) -> None:
    prepare(repository)
    plain = save(repository, "1")
    learned = plain.model_copy(
        update={
            "forecast_id": "forecast-2",
            "signals_ref": (),
            "calibrated": True,
            "safe_mode": True,
            "learned_state_version": "state-1",
        }
    )

    repository.save_forecasts(run_of("2"), [], [learned])

    assert repository.load_forecasts(forecast_id="forecast-2") == [learned]
    [first] = repository.load_forecasts(forecast_id="forecast-1")
    assert (first.calibrated, first.safe_mode, first.learned_state_version) == (False, False, None)


@pytest.mark.parametrize("regime", [*REGIMES, None])
def test_the_market_regime_is_saved_and_read_back(
    repository: SqliteRepository, regime: str | None
) -> None:
    prepare(repository)
    plain = save(repository, "1")
    changed = plain.model_copy(
        update={
            "forecast_id": "forecast-2",
            "signals_ref": (),
            "regime": regime,
            "model_spec_version": "spec00000002",
        }
    )

    repository.save_forecasts(run_of("2"), [], [changed])

    assert repository.load_forecasts(forecast_id="forecast-2") == [changed]
    assert repository.scoring_forecasts(model_spec_version="spec00000002") == [changed]


@pytest.mark.parametrize("table", ["forecasts", "signals", "forecast_signals"])
@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE {table} SET rowid = rowid",
        "DELETE FROM {table}",
        "INSERT OR REPLACE INTO {table} SELECT * FROM {table}",
    ],
)
def test_nothing_can_be_changed_or_deleted(
    repository: SqliteRepository, table: str, statement: str
) -> None:
    prepare(repository)
    save(repository, "1")

    with pytest.raises(sqlite3.DatabaseError, match="không được"):
        repository.connection.execute(statement.format(table=table))


def test_a_failed_save_keeps_nothing(repository: SqliteRepository) -> None:
    prepare(repository)
    saved = save(repository, "1")
    fresh = saved.model_copy(update={"forecast_id": "forecast-new", "signals_ref": ()})

    with pytest.raises(sqlite3.DatabaseError):
        repository.save_forecasts(run_of("1"), [], [fresh, saved])

    assert len(repository.load_forecasts()) == 1
    assert len(repository.load_signals()) == 1


def test_running_again_keeps_both_copies(repository: SqliteRepository) -> None:
    prepare(repository)
    save(repository, "1")
    save(repository, "2", created_at=NOW + timedelta(hours=1))

    found = repository.load_forecasts(symbol="MBB", as_of=AS_OF)

    assert [f.run_id for f in found] == [run_of("1"), run_of("2")]


def test_scoring_takes_the_earliest_live_forecast_of_each_model(
    repository: SqliteRepository,
) -> None:
    prepare(repository)
    save(repository, "late", created_at=NOW + timedelta(hours=2))
    save(repository, "not-live", created_at=NOW - timedelta(hours=1), live=False)
    # Ghi bằng múi giờ khác: 16:00+02:00 là 14:00 UTC, sớm nhất trong các bản thật.
    early = datetime.fromisoformat("2024-06-28T16:00:00+02:00")
    save(repository, "first", created_at=early)
    save(repository, "other-model", created_at=NOW + timedelta(hours=3), spec="spec00000002")

    found = repository.scoring_forecasts()

    assert sorted(f.run_id or "" for f in found) == sorted([run_of("first"), run_of("other-model")])
    [only] = repository.scoring_forecasts(model_spec_version="spec00000002")
    assert only.run_id == run_of("other-model")


def save_challenger_copy(
    repository: SqliteRepository, champion: Forecast, name: str = "challenger"
) -> Forecast:
    """Bản challenger của một dự báo champion: cùng khóa, khác vai trò, gắn thí nghiệm."""
    if repository.get_experiment("e1") is None:
        repository.create_experiment(
            Experiment(experiment_id="e1", registered_at=NOW, hypothesis="h", success_criteria="c")
        )
    copy = champion.model_copy(
        update={
            "forecast_id": f"forecast-{name}",
            "role": "challenger",
            "experiment_id": "e1",
        }
    )
    repository.save_forecasts(champion.run_id or "", [], [copy])
    return copy


def test_reading_forecasts_returns_only_the_champion_by_default(
    repository: SqliteRepository,
) -> None:
    prepare(repository)
    champion = save(repository, "1")
    challenger = save_challenger_copy(repository, champion)

    for read in (repository.load_forecasts, repository.scoring_forecasts):
        assert read() == [champion]
        assert read(role="champion") == [champion]
        assert read(role="challenger") == [challenger]
        assert {item.role for item in read(role=None)} == {"champion", "challenger"}
    # Mã dự báo cụ thể cũng theo vai trò: quên ghi vai trò thì không thấy challenger.
    assert repository.load_forecasts(forecast_id="forecast-challenger") == []
    [found] = repository.load_forecasts(forecast_id="forecast-challenger", role="challenger")
    assert found.experiment_id == "e1"


def test_a_forecast_leads_to_its_signals_configuration_and_run(
    repository: SqliteRepository,
) -> None:
    prepare(repository)
    save(repository, "1")
    save(repository, "2")
    [forecast] = repository.load_forecasts(forecast_id="forecast-1")

    [signal] = repository.load_signals(signal_ids=forecast.signals_ref)
    config = repository.get_config_version(forecast.config_version or "")
    run = repository.get_run(forecast.run_id or "", "analyze", forecast.symbol)

    assert signal.signal_id == "signal-1"
    assert signal.rationale[0].values == {"x": 1.5}
    assert signal.metadata["key_levels"] == {"supports": [9.0], "resistances": []}
    assert config is not None
    assert config.snapshot == {"a": 1}
    assert run is not None
    assert run.target_session == AS_OF


def test_a_forecast_leads_to_the_raw_files_it_used(repository: SqliteRepository) -> None:
    prepare(repository)
    save(repository, "1")

    files = repository.forecast_sources("forecast-1")

    assert [f.file_id for f in files] == ["csv_cafef:raw:1"]


def test_the_input_hash_can_be_computed_again_from_stored_data(
    repository: SqliteRepository,
) -> None:
    prepare(repository)
    days = price_table(rising(60))
    incoming = days.assign(
        symbol="MBB", derived=False, file_id="csv_cafef:raw:1", ingested_at=pd.Timestamp(NOW)
    )
    repository.save_symbol_prices("MBB", merge_bars(incoming.iloc[0:0], incoming), None)
    repository.save_index_bars("VNINDEX", days.assign(file_id="csv_cafef:raw:1"))

    def fingerprint(bars: pd.DataFrame, index_bars: pd.DataFrame) -> str:
        return data_fingerprint(
            bars=bars,
            index_bars=index_bars,
            actions=[],
            history_start=date(2020, 1, 1),
            as_of=date(2020, 3, 2),
        )

    stored = fingerprint(repository.load_bars("MBB"), repository.load_index_bars("VNINDEX"))

    assert stored == fingerprint(incoming, days)
