"""`scoring_rows`: đúng các dòng thống kê chính, trong một truy vấn nối (FR-019)."""

from datetime import timedelta

import pytest

from stock_analysis.adapters.storage.sqlite.repository import SqliteRepository
from tests.contract.test_repository_forecasts import NOW, prepare, save
from tests.contract.test_repository_outcomes import batch

SPEC_A, SPEC_B = "spec-a", "spec-b"


@pytest.fixture
def world(repository: SqliteRepository) -> SqliteRepository:
    """Mỗi dự báo là một khóa riêng nhờ model spec riêng, trừ hai dự báo cố ý trùng khóa."""
    prepare(repository)
    forecasts = {
        "a": save(repository, "a", spec=SPEC_A),
        # Cùng khóa với `a` nhưng tạo muộn hơn: không phải dự báo thật đầu tiên.
        "a-later": save(repository, "a-later", spec=SPEC_A, created_at=NOW + timedelta(hours=2)),
        # Không phải dự báo thật.
        "a-backfill": save(repository, "a-backfill", spec=SPEC_A, live=False),
        "b": save(repository, "b", spec=SPEC_B),
        "suspect": save(repository, "suspect", spec="spec-suspect"),
        "unevaluable": save(repository, "unevaluable", spec="spec-unevaluable"),
        "replaced": save(repository, "replaced", spec="spec-replaced"),
    }
    repository.save_outcomes(
        [
            batch(forecasts["a"], "o-a"),
            batch(forecasts["a-later"], "o-a-later"),
            batch(forecasts["a-backfill"], "o-a-backfill"),
            batch(forecasts["b"], "o-b"),
            batch(forecasts["suspect"], "o-suspect", status="suspect", reason="giá bị sửa"),
            batch(
                forecasts["unevaluable"],
                "o-unevaluable",
                status="unevaluable",
                reason="tạm ngừng",
                actual=None,
                hit=None,
                directional_hit=None,
                brier=None,
            ),
            batch(forecasts["replaced"], "o-replaced"),
        ]
    )
    # Chấm lại: dòng `ok` cũ bị thay bằng dòng `suspect`, nên không còn trong thống kê chính.
    repository.save_outcomes(
        [
            batch(
                forecasts["replaced"],
                "o-replaced-2",
                status="suspect",
                reason="nguồn sửa dữ liệu",
                supersedes="o-replaced",
            )
        ]
    )
    return repository


def test_only_the_primary_ok_rows_of_live_forecasts_are_returned(world: SqliteRepository) -> None:
    rows = world.scoring_rows()

    assert sorted(row.forecast.forecast_id or "" for row in rows) == ["forecast-a", "forecast-b"]


def test_each_row_carries_its_outcome_baselines_and_signals(world: SqliteRepository) -> None:
    [row] = world.scoring_rows(model_spec_version=SPEC_A)

    assert row.forecast.forecast_id == "forecast-a"
    assert row.outcome.outcome_id == "o-a"
    assert row.outcome.status == "ok"
    assert sorted(item.baseline for item in row.baselines) == ["majority", "random"]
    assert [item.analyzer_id for item in row.signals] == ["trend"]
    assert sorted(row.baselines, key=lambda item: item.baseline) == sorted(
        world.load_baseline_outcomes("o-a"), key=lambda item: item.baseline
    )


def test_the_filter_keeps_the_model_specs_apart(world: SqliteRepository) -> None:
    assert [
        r.forecast.model_spec_version for r in world.scoring_rows(model_spec_version=SPEC_B)
    ] == [SPEC_B]
    assert world.scoring_rows(model_spec_version="spec-unknown") == []


@pytest.mark.parametrize("spec", ["spec-suspect", "spec-unevaluable", "spec-replaced"])
def test_suspect_unevaluable_and_replaced_rows_are_excluded(
    world: SqliteRepository, spec: str
) -> None:
    assert world.scoring_rows(model_spec_version=spec) == []


def test_it_runs_as_one_select(world: SqliteRepository) -> None:
    statements: list[str] = []
    world.connection.set_trace_callback(statements.append)
    try:
        rows = world.scoring_rows()
    finally:
        world.connection.set_trace_callback(None)

    assert len(rows) == 2
    selects = [text for text in statements if text.lstrip().upper().startswith("SELECT")]
    assert len(selects) == 1


def test_a_database_without_outcomes_gives_no_rows(repository: SqliteRepository) -> None:
    assert repository.scoring_rows() == []
