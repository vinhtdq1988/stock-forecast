"""Báo cáo chung của ba cách tổng hợp, và tái học hằng ngày của cách mới (spec 003, US3)."""

import json
from collections.abc import Callable
from datetime import date, datetime
from pathlib import Path
from typing import Any

import pandas as pd
import pytest
import yaml

from stock_analysis.backtest.engine import COLUMNS
from stock_analysis.pipeline import backtest, backtest_extras
from stock_analysis.pipeline.scorecard import operating_forecasts
from tests.helpers.backtest_world import NOW, BacktestWorld, create_backtest_world
from tests.helpers.learning_world import LEARNING, evening
from tests.helpers.ml_learning import open_ml_challenger
from tests.helpers.promotions import promote
from tests.integration.test_cli_backtest import NEW, sa, sa_json

IDS = ["weighted_vote", "meta_model", "regime_weighted"]
REGIME = {"volatility_sessions": 10, "history_sessions": 60, "trend_sessions": 20}
PARAMS: dict[str, dict[str, Any]] = {
    "meta_model": {
        **REGIME,
        "calibration_sessions": 20,
        "min_train_sessions": 20,
        "min_class_samples": 2,
        "max_brier_excess": 10.0,
    },
    "regime_weighted": {**REGIME, "min_regime_effective": 1.0},
}


def overlay(name: str) -> dict[str, Any]:
    return {
        "aggregator": {"id": name, "params": PARAMS[name]},
        "learning": {**LEARNING, "refit_every": 20},
    }


@pytest.fixture
def world(tmp_path: Path, fixed_clock: Callable[[datetime], None]) -> BacktestWorld:
    """Vùng phát triển dài sáu tháng, đủ cho meta-model học được."""
    fixed_clock(NOW)
    found = create_backtest_world(tmp_path / "world")
    found.reload(
        backtest={
            "test_windows": {
                "first": date(2019, 9, 1),
                "last": date(2020, 4, 30),
                "length_months": 1,
                "locked_from": date(2020, 3, 1),
            },
            "min_train_sessions": 60,
        }
    )
    found.repository.close()
    return found


def test_one_report_compares_the_three_aggregators(
    world: BacktestWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    given: list[tuple[str, int]] = []
    real = backtest_extras.learn_walk_forward

    def spy(forecasts: Any, signals: Any, **changes: Any) -> Any:
        given.append((changes["aggregator"].id, id(signals)))
        return real(forecasts, signals, **changes)

    monkeypatch.setattr(backtest_extras, "learn_walk_forward", spy)
    path = world.directory / "phu.yaml"
    path.write_text(yaml.safe_dump(overlay("meta_model")), encoding="utf-8")
    base = world.context().model_spec_version
    assert sa(world, *NEW, "--overlay", str(path)).exit_code == 0

    code, payload = sa_json(world, "backtest", "--experiment", "phase1", "--overlay", str(path))

    assert code == 0, payload
    [run] = world.repository.list_backtest_runs()
    found = run.metrics["aggregators"]
    assert set(found["variants"]) == set(IDS)
    # Cùng tín hiệu và cùng tập ngày.
    assert sorted(name for name, _ in given) == sorted(IDS)
    assert len({signals for _, signals in given}) == 1
    for horizon in ("h5", "h20"):
        rows = [found["variants"][name]["horizons"][horizon] for name in IDS]
        assert len({row["n_days"] for row in rows}) == 1
        assert rows[0]["n_days"] > 0
        assert rows[0]["versus_base"] is None
        assert all(row["versus_base"]["sessions"] == row["n_days"] for row in rows[1:])
    # Mỗi cách là một biến thể đã thử.
    specs = {item["spec"] for item in found["variants"].values()}
    assert len(specs) == 3
    assert specs <= set(run.metrics["variant_specs"])
    assert run.metrics["n_variants"] == 3
    # Meta-model đã học được, nên số so với champion là của chính nó chứ không phải của bỏ phiếu.
    learned = found["variants"]["meta_model"]["horizons"]["h5"]["brier"]
    assert learned != found["variants"]["weighted_vote"]["horizons"]["h5"]["brier"]
    assert any(item["improvement"] for item in run.metrics["comparison"]["horizons"].values())
    # Giám sát dùng dự báo đã học, không dùng dự báo bỏ phiếu của engine.
    store = world.context().artifact_store()
    used, voted = operating_forecasts(store, run), store.load_forecasts(run.run_id)
    assert used["state_id"].notna().all()
    assert set(COLUMNS) <= set(used.columns)
    both = used.merge(voted, on=["symbol", "horizon", "as_of_date"], suffixes=("", "_vote"))
    assert len(both) == len(used) > 0
    assert (both["p_up"] != both["p_up_vote"]).any()
    assert (both["actual"].fillna("") == both["actual_vote"].fillna("")).all()
    report = (Path(payload["items"][0]["report_path"]).parent / "aggregators.md").read_text(
        encoding="utf-8"
    )
    assert all(f"`{name}`" in report for name in IDS)
    assert "không phải khuyến nghị đầu tư" in report
    # Đo xong không đổi cấu hình gốc và không tự promotion.
    assert world.context().model_spec_version == base
    assert world.repository.load_promotions() == []
    world.repository.close()


def test_a_champion_that_must_learn_is_measured_with_what_it_learned(
    world: BacktestWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    spec = promote(world.context(), date(2020, 1, 2), overlay=overlay("meta_model"), name="truoc")
    seen: list[pd.DataFrame] = []
    real = backtest._comparison

    def spy(champion: Any, config: Any, own: pd.DataFrame, other: Any, **changes: Any) -> Any:
        seen.append(own)
        return real(champion, config, own, other, **changes)

    monkeypatch.setattr(backtest, "_comparison", spy)
    path = world.directory / "phu.yaml"
    path.write_text(yaml.safe_dump(overlay("regime_weighted")), encoding="utf-8")
    assert sa(world, *NEW, "--overlay", str(path)).exit_code == 0

    code, payload = sa_json(world, "backtest", "--experiment", "phase1", "--overlay", str(path))

    assert code == 0, payload
    [run] = world.repository.list_backtest_runs()
    voted = world.context().artifact_store().load_forecasts(run.run_id)
    world.repository.close()
    assert run.metrics["comparison"]["champion_spec"] == spec
    [champion] = seen
    learned = champion[champion["state_id"].notna()]
    # Hai mô hình có cùng phương pháp, nên dự báo của engine đều là cùng một phép bỏ phiếu.
    both = learned.merge(voted, on=["symbol", "horizon", "as_of_date"], suffixes=("", "_vote"))
    assert len(both) == len(learned) > 0
    assert (both["p_up"] != both["p_up_vote"]).any()


def test_the_base_configuration_has_no_shared_report(world: BacktestWorld) -> None:
    assert sa(world, *NEW).exit_code == 0

    code, payload = sa_json(world, "backtest", "--from", "2020-01-01", "--to", "2020-01-31")

    assert code == 0, payload
    [run] = world.repository.list_backtest_runs()
    world.repository.close()
    assert "aggregators" not in run.metrics


def test_an_aggregator_that_must_learn_is_refused_without_learning(world: BacktestWorld) -> None:
    path = world.directory / "phu.yaml"
    path.write_text(
        yaml.safe_dump({"aggregator": {"id": "meta_model", "params": {}}}), encoding="utf-8"
    )
    assert sa(world, *NEW, "--overlay", str(path)).exit_code == 0

    code, payload = sa_json(world, "backtest", "--experiment", "phase1", "--overlay", str(path))

    assert code == 2
    assert "learning.enabled" in json.dumps(payload, ensure_ascii=False)
    assert world.repository.list_backtest_runs() == []
    world.repository.close()


@pytest.mark.parametrize("name", ["meta_model", "regime_weighted"])
def test_the_nightly_refit_learns_the_new_parameters(world: BacktestWorld, name: str) -> None:
    spec = open_ml_challenger(world, overlay(name))
    session = date(2020, 4, 28)
    world.clock.set(evening(session))

    found = world.context().learn(session=session, spec=spec)

    assert found.outcome == "candidate", found.message
    [state] = world.repository.load_learned_states(model_spec_version=spec)
    world.repository.close()
    learned = [
        item.meta_model if name == "meta_model" else item.regime_weights
        for item in state.params.values()
    ]
    assert all(learned)
