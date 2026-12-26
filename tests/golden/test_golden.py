"""Đầu ra trên dữ liệu mẫu so với bản đã lưu (`expected.json`).

Mỗi thành phần lưu kèm `version`. Giá trị đổi mà `version` không đổi thì test thất bại: đổi
logic phải đi cùng tăng `version`. Sau khi tăng `version` và tự kiểm tra lại số liệu, tạo lại
bản lưu bằng `uv run python -m tests.golden.test_golden`.
"""

import json
import math
import tempfile
from collections import Counter
from collections.abc import Mapping
from datetime import date
from pathlib import Path
from typing import Any

import pandas as pd
import pytest

from stock_analysis.aggregators.frame import FRAME_VERSION
from stock_analysis.aggregators.meta_model import META_FEATURE_VERSION, meta_names
from stock_analysis.core.adjustment.factors import ADJUSTMENT_VERSION
from stock_analysis.core.adjustment.series import adjust_series
from stock_analysis.core.analyzer import run_analyzers
from stock_analysis.core.context import AnalysisContext
from stock_analysis.core.forecasting import ForecastModel, forecast_days
from stock_analysis.core.labels import LABELS_VERSION, make_labels
from stock_analysis.core.learned import LearnedParams
from stock_analysis.core.models import CorporateAction, Instrument, Signal
from stock_analysis.core.ports import AggregatorExtras
from stock_analysis.indicators.engine import IndicatorEngine
from stock_analysis.registry import default_registry
from tests.helpers.extra_data import full_extra
from tests.helpers.indicators import load_builtin_plugins
from tests.helpers.ml_world import model as fixed_model
from tests.helpers.pipeline_world import SYMBOLS, World, create_world
from tests.helpers.signals import signal

EXPECTED = Path(__file__).with_name("expected.json")
AS_OF = date(2024, 6, 28)
# Dữ liệu mẫu gồm các đoạn rời rạc, khác nhau giữa các mã: mỗi mốc lấy phiên cuối cùng không
# sau ngày đó. Hai mốc 01/2023 là phiên quy đổi.
CHECKPOINTS = (date(2018, 1, 15), date(2019, 9, 30), date(2023, 1, 5), date(2023, 1, 12), AS_OF)
# Mọi mã có giá ở các ngày này và đủ phiên cho mọi phương pháp.
ANALYSIS_DAYS = (date(2023, 3, 31), date(2023, 12, 29), AS_OF)
TOLERANCE = 1e-9

Snapshot = dict[str, dict[str, Any]]


def _number(value: float) -> float | None:
    return None if math.isnan(value) else float(value)


def _row(table: pd.DataFrame, position: int) -> dict[str, float | None]:
    return {str(name): _number(float(value)) for name, value in table.iloc[position].items()}


def _position(bars: pd.DataFrame, day: date) -> int:
    position = int(bars["date"].searchsorted(pd.Timestamp(day), side="right")) - 1
    assert position >= 0, f"dữ liệu mẫu không có phiên nào đến {day}"
    return position


class _Data:
    """Giá gốc (gồm phiên quy đổi), sự kiện và VNINDEX lấy từ pipeline thật."""

    def __init__(self, world: World) -> None:
        world.ingest()
        loaded = world.load()
        self.config = world.config
        self.calendar = world.calendar
        self.actions: dict[str, tuple[CorporateAction, ...]] = {
            item.symbol: tuple(item.actions) for item in loaded.symbols
        }
        self.bars = {symbol: world.repository.load_bars(symbol) for symbol in SYMBOLS}
        self.index = world.repository.load_index_bars("VNINDEX")

    def adjusted(self, symbol: str) -> pd.DataFrame:
        """Chuỗi từ `history_start`, điều chỉnh đến `AS_OF`."""
        bars = self.bars[symbol]
        bars = bars[bars["date"] >= pd.Timestamp(self.config.analysis.history_start)]
        return adjust_series(bars, self.actions[symbol], as_of=AS_OF)


def _model(data: _Data, *, enabled_only: bool) -> ForecastModel:
    """`enabled_only=False` để ghi bản lưu của cả phương pháp đang tắt."""
    config = data.config
    chosen = [item for item in config.analyzers if item.enabled or not enabled_only]
    return ForecastModel(
        analyzers=tuple(
            default_registry.create("analyzer", item.id, item.params) for item in chosen
        ),
        weights={item.id: item.weight for item in chosen},
        aggregator=default_registry.create(
            "aggregator", config.aggregator.id, config.aggregator.params
        ),
        settings=config.aggregator,
        labels=config.labels,
        indicators=IndicatorEngine(config.indicators),
    )


def _adjustment(data: _Data) -> dict[str, Any]:
    values: dict[str, Any] = {}
    start = data.config.analysis.history_start
    for symbol in SYMBOLS:
        adjusted = data.adjusted(symbol)
        raw = data.bars[symbol]
        derived = raw.loc[raw["derived"] & (raw["date"] >= pd.Timestamp(start)), "date"]
        values[symbol] = {
            "events": [
                [str(a.ex_date), a.type, a.factor]
                for a in data.actions[symbol]
                if start <= a.ex_date <= AS_OF
            ],
            "derived": [str(day.date()) for day in derived],
            "prices": {
                str(day): {
                    "session": str(adjusted["date"].iloc[_position(adjusted, day)].date()),
                    **{
                        column: float(adjusted[column].iloc[_position(adjusted, day)])
                        for column in ("open", "high", "low", "close", "volume")
                    },
                }
                for day in CHECKPOINTS
            },
        }
    return {"version": ADJUSTMENT_VERSION, "values": values}


def _indicators(data: _Data) -> Snapshot:
    bars = data.adjusted("MBB")
    engine = IndicatorEngine()
    result: Snapshot = {}
    for entry in default_registry.entries("indicator"):
        table = engine.compute("MBB", entry.id, bars)
        result[f"indicator:{entry.id}"] = {
            "version": entry.version,
            "values": {str(day): _row(table, _position(bars, day)) for day in CHECKPOINTS},
        }
    return result


def _signal(item: Signal) -> dict[str, Any]:
    return {
        "direction": item.direction,
        "strength": item.strength,
        "confidence": item.confidence,
        "reasons": [reason.code for reason in item.rationale],
        "metadata": item.metadata,
    }


def _analyzers(data: _Data) -> Snapshot:
    model = _model(data, enabled_only=False)
    # `ml_trend` không có trong cấu hình gốc và cần mô hình, nên thêm riêng với một mô hình cố định.
    learner = default_registry.create("analyzer", "ml_trend", {"top_features": 1})
    analyzers = (*model.analyzers, learner)
    # Mọi đặc trưng đều có hệ số khác 0, nên đổi cách tính một đặc trưng là lộ ra ngay.
    up = tuple((position + 1) / 100 for position in range(10))
    coefficients = (up, (0.0,) * 10, tuple(-value for value in up))
    models = {"h5": fixed_model(date(2019, 12, 31), coefficients=coefficients)}
    result: Snapshot = {f"analyzer:{a.id}": {"version": a.version, "values": {}} for a in analyzers}
    for symbol in SYMBOLS:
        for day in ANALYSIS_DAYS:
            ctx = AnalysisContext.from_raw(
                symbol=symbol,
                as_of=day,
                horizons=tuple(data.config.labels.horizons),
                bars=data.bars[symbol][
                    data.bars[symbol]["date"] >= pd.Timestamp(data.config.analysis.history_start)
                ],
                actions=data.actions[symbol],
                index_bars=data.index,
                indicators=model.indicators,
                models=models,
            )
            assert ctx.bars["date"].iloc[-1].date() == day, (symbol, day)
            outcome = run_analyzers(analyzers, ctx)
            assert not outcome.errors, outcome.errors
            # `quant` cần 250 phiên; mốc sớm nhất của dữ liệu mẫu chưa đủ nên được phép bỏ qua.
            assert set(outcome.skipped) <= {"quant"}, outcome.skipped
            for item in outcome.signals:
                values = result[f"analyzer:{item.analyzer_id}"]["values"]
                values[f"{symbol} {day} {item.horizon}"] = _signal(item)
    return result


def _extra_analyzers(data: _Data) -> Snapshot:
    """Hai phương pháp dùng dữ liệu bổ sung, đo trên một mã và một ngày với dữ liệu cố định."""
    bars = data.bars["MBB"]
    bars = bars[bars["date"] >= pd.Timestamp(data.config.analysis.history_start)]
    ctx = AnalysisContext.from_raw(
        symbol="MBB",
        as_of=AS_OF,
        horizons=tuple(data.config.labels.horizons),
        bars=bars,
        actions=data.actions["MBB"],
        index_bars=data.index,
        indicators=IndicatorEngine(data.config.indicators),
        extra=full_extra([day.date() for day in bars["date"]], net=1e10),
    )
    result: Snapshot = {}
    for name in ("fundamental", "market_context"):
        analyzer = default_registry.create("analyzer", name, {})
        result[f"analyzer:{name}"] = {
            "version": analyzer.version,
            "values": {f"MBB {AS_OF} {s.horizon}": _signal(s) for s in analyzer.analyze(ctx)},
        }
    return result


def _aggregator(data: _Data) -> Snapshot:
    signals = [
        signal("trend", 1, 0.6, 0.5),
        signal("momentum", 0, 0.9, 1.0),
        signal("volatility_breakout", -1, 1.0, 0.5),
    ]
    model = _model(data, enabled_only=True)
    # Hai cách tổng hợp đang tắt cần tham số đã học, nên dùng tham số cố định.
    names = meta_names(sorted(model.weights))
    up = tuple((position + 1) / 10 for position in range(len(names)))
    zeros = (0.0,) * len(names)
    params = LearnedParams(
        weights=dict(model.weights),
        meta_model=fixed_model(
            feature_version=META_FEATURE_VERSION,
            features=names,
            means=zeros,
            scales=(1.0,) * len(names),
            coefficients=(up, zeros, tuple(-value for value in up)),
        ),
        regime_weights={"trending_up": {"trend": 0.6, "momentum": 0.3, "volatility_breakout": 0.1}},
    )
    extras = AggregatorExtras("trending_up", params)
    found = {model.aggregator.id: model.aggregator.combine(signals, model.weights)}
    versions = {model.aggregator.id: model.aggregator.version}
    for name in ("meta_model", "regime_weighted"):
        aggregator = default_registry.create("aggregator", name, {})
        found[name] = aggregator.combine(signals, model.weights, extras)
        versions[name] = aggregator.version
    return {
        f"aggregator:{name}": {
            "version": versions[name],
            "values": combination.model_dump(mode="json"),
        }
        for name, combination in found.items()
    }


def _labels(data: _Data) -> dict[str, Any]:
    bars = data.adjusted("MBB")
    atr = IndicatorEngine().compute("MBB", "atr", bars, n=14)["atr"]
    values: dict[str, Any] = {}
    for horizon in data.config.labels.horizons:
        labels = make_labels(
            bars, horizon, labels=data.config.labels, calendar=data.calendar, atr14=atr
        )
        values[horizon] = {
            "counts": dict(sorted(Counter(label or "none" for label in labels).items())),
            "days": {str(day): labels.iloc[_position(bars, day)] for day in CHECKPOINTS},
        }
    return {"version": LABELS_VERSION, "values": values}


def _forecast(data: _Data, versions: str) -> dict[str, Any]:
    model = _model(data, enabled_only=True)
    values: dict[str, Any] = {}
    for symbol in SYMBOLS:
        configured = next(i for i in data.config.universe.symbols if i.symbol == symbol)
        [result] = forecast_days(
            model,
            instrument=Instrument.model_validate(configured.model_dump()),
            bars=data.bars[symbol],
            actions=data.actions[symbol],
            index_bars=data.index,
            days=[AS_OF],
            min_history_sessions=data.config.quality.min_history_sessions,
            history_start=data.config.analysis.history_start,
        )
        assert not result.skip_reasons, result.skip_reasons
        for item in result.forecasts:
            values[f"{symbol} {item.horizon}"] = item.model_dump(mode="json", exclude_defaults=True)
    return {"version": versions, "values": values}


def build_snapshot(directory: Path) -> Snapshot:
    load_builtin_plugins()
    world = create_world(directory)
    try:
        data = _Data(world)
        components: Snapshot = {
            "adjustment": _adjustment(data),
            "labels": _labels(data),
            **_indicators(data),
            **_analyzers(data),
            **_extra_analyzers(data),
            **_aggregator(data),
        }
        versions = ",".join(
            [f"{name}@{part['version']}" for name, part in sorted(components.items())]
            + [FRAME_VERSION]
        )
        components["forecast"] = _forecast(data, versions)
    finally:
        world.repository.close()
    # Cùng dạng với dữ liệu đọc từ file.
    loaded: Snapshot = json.loads(json.dumps(components, allow_nan=False))
    return loaded


def differences(expected: Any, actual: Any, path: str = "") -> list[str]:
    """Số thực được lệch tối đa 1e-9; mọi thứ khác phải trùng hẳn."""
    if isinstance(expected, Mapping) and isinstance(actual, Mapping):
        found = [f"{path}/{key}: chỉ có ở một phía" for key in sorted(set(expected) ^ set(actual))]
        for key in sorted(set(expected) & set(actual)):
            found += differences(expected[key], actual[key], f"{path}/{key}")
        return found
    if isinstance(expected, list) and isinstance(actual, list) and len(expected) == len(actual):
        found = []
        for position, (old, new) in enumerate(zip(expected, actual, strict=True)):
            found += differences(old, new, f"{path}/{position}")
        return found
    if isinstance(expected, float) and isinstance(actual, int | float):
        same = math.isclose(expected, actual, rel_tol=TOLERANCE, abs_tol=TOLERANCE)
    else:
        same = type(expected) is type(actual) and expected == actual
    return [] if same else [f"{path}: đã lưu {expected!r}, nay là {actual!r}"]


@pytest.fixture(scope="module")
def actual(tmp_path_factory: pytest.TempPathFactory) -> Snapshot:
    return build_snapshot(tmp_path_factory.mktemp("golden"))


@pytest.fixture(scope="module")
def expected() -> Snapshot:
    assert EXPECTED.exists(), f"Chưa có {EXPECTED.name}"
    loaded: Snapshot = json.loads(EXPECTED.read_text(encoding="utf-8"))
    return loaded


def test_every_component_is_recorded(expected: Snapshot, actual: Snapshot) -> None:
    assert sorted(actual) == sorted(expected)


def test_outputs_change_only_together_with_the_version(
    expected: Snapshot, actual: Snapshot
) -> None:
    problems = []
    for name in sorted(set(expected) & set(actual)):
        old, new = expected[name], actual[name]
        if old["version"] != new["version"]:
            problems.append(f"{name}: version đã đổi, hãy kiểm tra rồi tạo lại {EXPECTED.name}")
        elif found := differences(old["values"], new["values"], name):
            problems.append(f"{name}: kết quả đổi mà version không đổi; {'; '.join(found[:5])}")

    assert not problems, "\n".join(problems)


def test_adding_components_does_not_change_the_recorded_forecast(
    expected: Snapshot, actual: Snapshot
) -> None:
    """Thêm thành phần làm `forecast.version` đổi, nên giá trị phải được so riêng."""
    assert differences(expected["forecast"]["values"], actual["forecast"]["values"]) == []


def test_a_change_beyond_the_tolerance_is_reported() -> None:
    assert differences({"a": [1.0, "UP"]}, {"a": [1.0 + 1e-12, "UP"]}) == []
    assert differences({"a": 1.0}, {"a": 1.0 + 1e-6})
    assert differences({"a": "UP"}, {"a": "DOWN"})
    assert differences({"a": 1}, {"b": 1})


def main() -> None:
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as directory:
        snapshot = build_snapshot(Path(directory))
    text = json.dumps(snapshot, ensure_ascii=False, indent=1, sort_keys=True)
    EXPECTED.write_text(text + "\n", encoding="utf-8", newline="\n")
    print(f"Đã ghi {EXPECTED}: {len(snapshot)} thành phần")


if __name__ == "__main__":
    main()
