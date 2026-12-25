"""Hai phương pháp giả cho test ablation: một ngẫu nhiên, một có tín hiệu cài sẵn.

Chỉ dùng trong test, không đăng ký vào sổ chung. Phương pháp cài sẵn biết giá tương lai vì
dữ liệu là dữ liệu mô phỏng; sản phẩm thật không có đường nào đưa dữ liệu tương lai vào phương pháp.
"""

import dataclasses
import zlib
from collections.abc import Mapping, Sequence
from datetime import date

import numpy as np
from pydantic import BaseModel

from stock_analysis.cli.composition import build_forecast_model
from stock_analysis.config.schema import AppConfig
from stock_analysis.core.context import AnalysisContext
from stock_analysis.core.forecasting import ForecastModel
from stock_analysis.core.models import DataRequirements, Direction, Reason, Signal


class _NoParams(BaseModel):
    """Phương pháp giả không có tham số."""


def _signal(
    ctx: AnalysisContext, analyzer: "DoubleAnalyzer", horizon: str, direction: Direction
) -> Signal:
    return Signal(
        symbol=ctx.symbol,
        as_of_date=ctx.as_of,
        analyzer_id=analyzer.id,
        analyzer_version=analyzer.version,
        horizon=horizon,
        direction=direction,
        strength=0.0 if direction == 0 else 0.9,
        confidence=0.0 if direction == 0 else 0.9,
        rationale=() if direction == 0 else (Reason(code="DOUBLE", text="phương pháp giả"),),
    )


class DoubleAnalyzer:
    """Cái chung của các phương pháp giả; lớp con cài `analyze`."""

    version = "1"
    Params: type[BaseModel] = _NoParams
    requires = DataRequirements(min_sessions=1)
    id = "double"

    def analyze(self, ctx: AnalysisContext) -> Sequence[Signal]:
        raise NotImplementedError


class RandomAnalyzer(DoubleAnalyzer):
    """Hướng ngẫu nhiên nhưng lặp lại được: cùng (mã, ngày, khung, seed) cho cùng hướng."""

    def __init__(self, analyzer_id: str = "coin", seed: int = 0) -> None:
        self.id = analyzer_id
        self.seed = seed

    def analyze(self, ctx: AnalysisContext) -> Sequence[Signal]:
        found = []
        for horizon in ctx.horizons:
            key = [self.seed, ctx.as_of.toordinal(), zlib.crc32(f"{ctx.symbol}|{horizon}".encode())]
            choice = int(np.random.default_rng(key).integers(-1, 2))
            direction: Direction = 1 if choice > 0 else (-1 if choice < 0 else 0)
            found.append(_signal(ctx, self, horizon, direction))
        return found


class PlantedAnalyzer(DoubleAnalyzer):
    """Nói đúng hướng tương lai. `closes[mã]` là giá đóng cửa theo ngày; `sessions[khung]` là số
    phiên của khung."""

    def __init__(
        self,
        closes: Mapping[str, Mapping[date, float]],
        sessions: Mapping[str, int],
        *,
        analyzer_id: str = "oracle",
        threshold: float = 0.01,
    ) -> None:
        self.id = analyzer_id
        self.threshold = threshold
        self._sessions = dict(sessions)
        self._days = {symbol: sorted(prices) for symbol, prices in closes.items()}
        self._closes = closes

    def analyze(self, ctx: AnalysisContext) -> Sequence[Signal]:
        days = self._days[ctx.symbol]
        prices = self._closes[ctx.symbol]
        position = days.index(ctx.as_of)
        found = []
        for horizon in ctx.horizons:
            target = position + self._sessions[horizon]
            direction: Direction = 0
            if target < len(days):
                change = prices[days[target]] / prices[ctx.as_of] - 1
                direction = (
                    1 if change > self.threshold else (-1 if change < -self.threshold else 0)
                )
            found.append(_signal(ctx, self, horizon, direction))
        return found


class BrokenAnalyzer(DoubleAnalyzer):
    """Luôn ném lỗi, để kiểm tra cô lập lỗi."""

    def __init__(self, analyzer_id: str = "broken") -> None:
        self.id = analyzer_id

    def analyze(self, ctx: AnalysisContext) -> Sequence[Signal]:
        raise RuntimeError("phương pháp giả bị lỗi")


def model_with(
    config: AppConfig, extra: Sequence[DoubleAnalyzer], *, keep_builtin: bool = True
) -> ForecastModel:
    """Mô hình của `config`, thêm các phương pháp giả với trọng số 1."""
    base = build_forecast_model(config)
    kept = tuple(base.analyzers) if keep_builtin else ()
    weights = dict(base.weights) if keep_builtin else {}
    weights.update({item.id: 1.0 for item in extra})
    return dataclasses.replace(base, analyzers=(*kept, *extra), weights=weights)
