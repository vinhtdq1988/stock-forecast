"""Hai phép kiểm chứng đối chứng của ablation (tiêu chí 2): qua engine thật, phương pháp có tín
hiệu cài sẵn phải được báo là có ý nghĩa, còn phương pháp ngẫu nhiên thì không.

Hai phương pháp giả nằm ở `tests/helpers/ablation_world.py`; phương pháp “cài sẵn” biết giá tương
lai vì dữ liệu là dữ liệu mô phỏng. Cửa sổ kiểm tra dài hơn thế giới mặc định để có đủ khối ngày
cho kiểm định hoán vị (xem `implement-report.md`, mục quyết định thiết kế).
"""

from collections.abc import Iterator
from datetime import date
from typing import Any

import pytest
import yaml

from stock_analysis.backtest.ablation import contributions
from stock_analysis.backtest.engine import EngineResult, engine_settings, run_engine
from stock_analysis.backtest.holdout import SymbolData, cut_data, cut_table
from stock_analysis.backtest.windows import evaluation_windows
from stock_analysis.core.forecasting import ForecastModel
from stock_analysis.core.models import Instrument
from stock_analysis.reporting.ablation_report import render_ablation_report
from tests.helpers.ablation_world import PlantedAnalyzer, RandomAnalyzer, model_with
from tests.helpers.backtest_world import SYMBOLS, BacktestWorld, calendar, create_backtest_world

SESSIONS = {"h5": 5, "h20": 20}
PERMUTATIONS = 499


@pytest.fixture(scope="module")
def world(tmp_path_factory: pytest.TempPathFactory) -> Iterator[BacktestWorld]:
    found = create_backtest_world(tmp_path_factory.mktemp("controls") / "world")
    text = yaml.safe_load(found.config_file.read_text(encoding="utf-8"))
    found.reload(
        backtest=text["backtest"]
        | {
            "test_windows": {
                "first": date(2019, 8, 1),
                "last": date(2020, 3, 31),
                "length_months": 1,
                "locked_from": date(2020, 3, 1),
            },
            "min_train_sessions": 60,
            "bootstrap": {"samples": 999, "block_multiple": 4, "confidence": 0.95},
        },
        significance={"permutations": PERMUTATIONS},
    )
    yield found
    found.repository.close()


@pytest.fixture(scope="module")
def measured(world: BacktestWorld) -> tuple[dict[str, Any], ForecastModel, EngineResult]:
    config = world.config
    windows = evaluation_windows(config.backtest.test_windows, calendar=calendar())
    settings = engine_settings(config, [w for w in windows if w.status != "locked"])
    data = []
    closes: dict[str, dict[date, float]] = {}
    for symbol in SYMBOLS:
        [instrument] = [i for i in config.universe.symbols if i.symbol == symbol]
        bars = world.repository.load_bars(symbol)
        closes[symbol] = {
            day.date(): float(price) for day, price in zip(bars["date"], bars["close"], strict=True)
        }
        data.append(
            cut_data(
                SymbolData(
                    instrument=Instrument.model_validate(instrument.model_dump()),
                    bars=bars,
                    actions=tuple(world.repository.load_actions(symbol)),
                ),
                settings.cutoff,
            )
        )
    model = model_with(
        config,
        [RandomAnalyzer("coin", seed=3), PlantedAnalyzer(closes, SESSIONS, analyzer_id="oracle")],
        keep_builtin=False,
    )
    result = run_engine(
        lambda: model,
        data,
        index_bars=cut_table(world.repository.load_index_bars("VNINDEX"), settings.cutoff),
        calendar=calendar(),
        settings=settings,
        record_signals=True,
    )
    assert result.signals is not None
    found = contributions(
        result.forecasts,
        result.signals,
        aggregator=model.aggregator,
        weights=model.weights,
        settings=model.settings,
        horizon_sessions=config.labels.horizons,
        bootstrap=config.backtest.bootstrap,
        significance=config.significance,
        seed=config.backtest.seed,
    )
    return found, model, result


def test_the_method_with_a_planted_signal_is_significant_and_the_random_one_is_not(
    measured: tuple[dict[str, Any], ForecastModel, EngineResult],
) -> None:
    found, _, _ = measured
    solo = found["horizons"]["h5"]["solo"]

    assert solo["oracle"]["significant"] is True
    assert solo["coin"]["significant"] is False
    assert solo["oracle"]["balanced_accuracy"] > solo["coin"]["balanced_accuracy"]


def test_removing_the_planted_method_hurts_and_removing_the_random_one_does_not(
    measured: tuple[dict[str, Any], ForecastModel, EngineResult],
) -> None:
    found, _, _ = measured
    horizon = found["horizons"]["h5"]

    assert horizon["drop"]["oracle"]["significant"] is True
    assert horizon["drop"]["coin"]["significant"] is False
    assert "oracle" not in horizon["negative"]


def test_the_report_marks_the_planted_method_and_not_the_random_one(
    measured: tuple[dict[str, Any], ForecastModel, EngineResult],
) -> None:
    found, _, _ = measured

    text = render_ablation_report(
        found,
        run_id="r",
        experiment_id="e",
        symbols=len(SYMBOLS),
        n_variants=3,
        n_variants_total=3,
        warnings=["cảnh báo thử"],
    )

    section = text.split("## Khung h5")[1].split("\n## ")[0]
    rows = [
        [cell.strip() for cell in line.strip().strip("|").split("|")]
        for line in section.splitlines()
        if line.startswith("|")
    ]
    ranking = {row[1]: row for row in rows if row[0].isdigit()}
    # Bảng Δ có 7 cột; hàng của ma trận tương quan ngắn hơn.
    drops = {row[0]: row for row in rows if row[0] in {"oracle", "coin"} and len(row) == 7}
    assert ranking["oracle"][-1] == "có ý nghĩa"
    assert ranking["coin"][-1] == "chưa đủ bằng chứng"
    assert drops["oracle"][-1] == "có ích, có ý nghĩa"
    assert drops["coin"][-1] != "có ích, có ý nghĩa"
