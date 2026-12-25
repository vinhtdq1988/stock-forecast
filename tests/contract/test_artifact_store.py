"""Kho kết quả backtest: ghi, đọc lại và `result_hash`."""

import copy
import json
from pathlib import Path
from typing import Any

import pandas as pd
import pytest

from stock_analysis.adapters.storage.artifacts import FileArtifactStore
from tests.helpers.backtest_report_data import RUN_ID, sample_forecasts, sample_metrics

OTHER_RUN = "99999999-2222-3333-4444-555555555555"


@pytest.fixture
def store(tmp_path: Path) -> FileArtifactStore:
    return FileArtifactStore(tmp_path / "artifacts")


def save(store: FileArtifactStore, run_id: str = RUN_ID) -> str:
    return store.save_backtest(
        run_id,
        forecasts=sample_forecasts(run_id),
        metrics=sample_metrics() | {"run_id": run_id},
        config_yaml="labels:\n  k: 0.5\n",
        report="# Báo cáo tiếng Việt\n",
        figures={"reliability_h5.png": b"\x89PNG-1"},
    )


def test_the_run_directory_has_the_four_parts(store: FileArtifactStore) -> None:
    directory = Path(save(store))

    assert directory == store.backtest_dir(RUN_ID)
    assert directory.name == RUN_ID
    assert directory.parent.name == "backtests"
    for name in ("forecasts.parquet", "metrics.json", "config.yaml", "report.md"):
        assert (directory / name).is_file()
    assert (directory / "figures" / "reliability_h5.png").read_bytes() == b"\x89PNG-1"


def test_parquet_json_and_report_read_back(store: FileArtifactStore) -> None:
    save(store)

    frame = store.load_forecasts(RUN_ID)
    metrics = store.load_metrics(RUN_ID)

    pd.testing.assert_frame_equal(frame, sample_forecasts(), check_dtype=False)
    assert metrics == json.loads(json.dumps(sample_metrics()))
    assert store.load_report(RUN_ID) == "# Báo cáo tiếng Việt\n"
    assert store.load_report(OTHER_RUN) is None


def test_a_saved_run_is_never_overwritten(store: FileArtifactStore) -> None:
    save(store)

    with pytest.raises(FileExistsError):
        save(store)


def test_a_failed_write_leaves_no_half_directory(store: FileArtifactStore) -> None:
    with pytest.raises(TypeError):
        store.save_backtest(
            RUN_ID,
            forecasts=sample_forecasts(),
            metrics={"broken": object()},
            config_yaml="",
            report="",
            figures={},
        )

    assert not store.backtest_dir(RUN_ID).exists()
    assert list(store.backtest_dir(RUN_ID).parent.glob("*")) == []


def sample_signals() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "symbol": ["AAA", "AAA"],
            "horizon": ["h5", "h5"],
            "analyzer_id": ["trend", "momentum"],
            "direction": [1, -1],
            "tags": ["", "hammer,doji"],
        }
    )


def test_signals_and_extra_reports_are_written_with_the_run(store: FileArtifactStore) -> None:
    directory = Path(
        store.save_backtest(
            RUN_ID,
            forecasts=sample_forecasts(),
            metrics=sample_metrics(),
            config_yaml="",
            report="# Báo cáo\n",
            figures={"correlation_h5.png": b"\x89PNG-2"},
            signals=sample_signals(),
            extra_reports={"ablation.md": "# Ablation\n"},
        )
    )

    pd.testing.assert_frame_equal(pd.read_parquet(directory / "signals.parquet"), sample_signals())
    assert (directory / "ablation.md").read_text(encoding="utf-8") == "# Ablation\n"
    assert (directory / "figures" / "correlation_h5.png").read_bytes() == b"\x89PNG-2"
    assert list(directory.parent.glob(".*")) == []


def test_without_signals_there_are_no_extra_files(store: FileArtifactStore) -> None:
    directory = Path(save(store))

    assert not (directory / "signals.parquet").exists()
    assert not (directory / "ablation.md").exists()


def test_the_hash_does_not_see_signals_or_extra_reports(store: FileArtifactStore) -> None:
    frame, metrics = sample_forecasts(), copy.deepcopy(sample_metrics())
    before = store.result_hash(frame, metrics)

    metrics["ablation"] = {"m": 3}
    metrics["variant_specs"] = ["spec00000001"]

    assert store.result_hash(frame, metrics) == before


def test_the_hash_ignores_what_may_change_between_runs(store: FileArtifactStore) -> None:
    frame, metrics = sample_forecasts(), sample_metrics()
    changed = copy.deepcopy(metrics) | {
        "run_id": OTHER_RUN,
        "experiment_id": "khac",
        "n_variants": 9,
        "n_variants_total": 99,
        "next_step_reason": "khác",
        "warnings": [],
        "created_at": "2030-01-01",
        "artifacts_path": "D:/khac",
    }
    for window in sample_windows(changed):
        window["status"] = "consumed"

    assert store.result_hash(sample_forecasts(OTHER_RUN), changed) == store.result_hash(
        frame, metrics
    )


def sample_windows(metrics: dict[str, Any]) -> list[dict[str, Any]]:
    windows: list[dict[str, Any]] = metrics["windows"]
    return windows


def _forecast(frame: pd.DataFrame, metrics: dict[str, Any]) -> None:
    frame.loc[0, "p_up"] = 0.61


def _metric(frame: pd.DataFrame, metrics: dict[str, Any]) -> None:
    metrics["horizons"]["h5"]["coverage"] += 0.001


def _data(frame: pd.DataFrame, metrics: dict[str, Any]) -> None:
    metrics["data_hash"] = "f" * 64


def _window(frame: pd.DataFrame, metrics: dict[str, Any]) -> None:
    metrics["windows"][0]["actual_sessions"] -= 1


def _step(frame: pd.DataFrame, metrics: dict[str, Any]) -> None:
    metrics["next_step"] = "phase_2_full"


@pytest.mark.parametrize("change", [_forecast, _metric, _data, _window, _step])
def test_the_hash_follows_the_results(store: FileArtifactStore, change: Any) -> None:
    frame, metrics = sample_forecasts(), copy.deepcopy(sample_metrics())
    before = store.result_hash(frame, metrics)

    change(frame, metrics)

    assert store.result_hash(frame, metrics) != before
    assert len(before) == 64
