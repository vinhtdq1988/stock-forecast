"""Giải thích của dự báo: chỉ thêm, ghi cùng transaction với dự báo (FR-012)."""

import sqlite3

import pytest

from stock_analysis.adapters.storage.sqlite.repository import SqliteRepository
from stock_analysis.core.models import Forecast, ForecastExplanation
from tests.contract.test_repository_forecasts import prepare, run_of, save


def explanation(
    forecast_id: str, lang: str = "vi", *, text: str = "Xu thế tăng.", backfilled: bool = False
) -> ForecastExplanation:
    return ForecastExplanation.model_validate(
        {
            "forecast_id": forecast_id,
            "lang": lang,
            "text": text,
            "template_version": "tpl000000001",
            "backfilled": backfilled,
        }
    )


def test_explanations_are_read_back_by_forecast_id(repository: SqliteRepository) -> None:
    prepare(repository)
    forecast = save(repository, "1")
    saved = [explanation("forecast-1", "vi"), explanation("forecast-1", "en", text="Uptrend.")]

    repository.save_explanations(saved)

    loaded = repository.load_explanations(["forecast-1"])
    assert sorted(loaded, key=lambda item: item.lang) == sorted(saved, key=lambda i: i.lang)
    assert repository.load_explanations([forecast.forecast_id or ""]) == loaded


def test_loading_explanations_of_other_forecasts_returns_nothing(
    repository: SqliteRepository,
) -> None:
    prepare(repository)
    save(repository, "1")
    repository.save_explanations([explanation("forecast-1")])

    assert repository.load_explanations(["forecast-other"]) == []
    assert repository.load_explanations([]) == []


def test_the_same_forecast_and_language_cannot_be_written_twice(
    repository: SqliteRepository,
) -> None:
    prepare(repository)
    save(repository, "1")
    repository.save_explanations([explanation("forecast-1", text="bản đầu")])

    with pytest.raises(sqlite3.DatabaseError, match="không được"):
        repository.save_explanations([explanation("forecast-1", text="bản sau")])

    [kept] = repository.load_explanations(["forecast-1"])
    assert kept.text == "bản đầu"


@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE forecast_explanations SET text = 'x'",
        "DELETE FROM forecast_explanations",
        "INSERT OR REPLACE INTO forecast_explanations SELECT * FROM forecast_explanations",
    ],
)
def test_nothing_can_be_changed_or_deleted(repository: SqliteRepository, statement: str) -> None:
    prepare(repository)
    save(repository, "1")
    repository.save_explanations([explanation("forecast-1")])

    with pytest.raises(sqlite3.DatabaseError, match="không được"):
        repository.connection.execute(statement)


def test_an_explanation_needs_an_existing_forecast(repository: SqliteRepository) -> None:
    prepare(repository)

    with pytest.raises(sqlite3.IntegrityError):
        repository.save_explanations([explanation("forecast-missing")])


def test_saving_forecasts_with_explanations_stores_both(repository: SqliteRepository) -> None:
    prepare(repository)
    forecast = _forecast_of("1", repository)

    repository.save_forecasts(
        run_of("2"),
        [],
        [forecast],
        explanations=[explanation("forecast-2"), explanation("forecast-2", "en")],
    )

    assert len(repository.load_explanations(["forecast-2"])) == 2


def test_a_failing_explanation_stops_the_forecast_from_being_saved(
    repository: SqliteRepository,
) -> None:
    prepare(repository)
    forecast = _forecast_of("1", repository)
    broken = [explanation("forecast-2"), explanation("forecast-2")]  # trùng khóa chính

    with pytest.raises(sqlite3.DatabaseError):
        repository.save_forecasts(run_of("2"), [], [forecast], explanations=broken)

    assert repository.load_forecasts(forecast_id="forecast-2") == []
    assert repository.load_explanations(["forecast-2"]) == []


def test_backfill_adds_to_an_existing_forecast_without_overwriting(
    repository: SqliteRepository,
) -> None:
    prepare(repository)
    save(repository, "1")
    repository.save_explanations([explanation("forecast-1", "vi", text="bản gốc")])

    missing = [explanation("forecast-1", "en", text="Uptrend.", backfilled=True)]
    repository.save_explanations(missing)

    by_lang = {item.lang: item for item in repository.load_explanations(["forecast-1"])}
    assert by_lang["vi"].text == "bản gốc"
    assert by_lang["vi"].backfilled is False
    assert by_lang["en"].backfilled is True


def _forecast_of(name: str, repository: SqliteRepository) -> Forecast:
    """Một dự báo mới (mã `forecast-2`) chưa được lưu: lấy dự báo mẫu rồi đổi mã."""
    base = save(repository, name)
    return base.model_copy(
        update={"forecast_id": "forecast-2", "signals_ref": (), "run_id": run_of("2")}
    )
