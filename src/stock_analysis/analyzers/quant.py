"""Phương pháp thống kê định lượng `quant` (F5.07).

Chọn chế độ bằng Hurst và ADF: xu hướng thì theo độ dốc hồi quy, hồi quy về trung bình thì đi
ngược z-score. Biến động EWMA cao chỉ giảm độ tin cậy; sức mạnh tương đối chỉ là chứng cứ phụ.
"""

import math
from collections.abc import Mapping, Sequence
from typing import Any, ClassVar

import numpy as np

from stock_analysis.config.schema import QuantParams
from stock_analysis.core.context import AnalysisContext
from stock_analysis.core.models import DataRequirements, Direction, Reason, Signal
from stock_analysis.indicators.relative import align_on_common_days, relative_strength
from stock_analysis.indicators.stationarity import adf_statistic, is_stationary
from stock_analysis.registry import register_analyzer

# Số phiên lấy trung vị để biết biến động đang cao bất thường hay không.
_VOL_REFERENCE = 250

_REASON_TEXTS: Mapping[str, str] = {
    "QUANT_TREND_UP": "Thống kê cho thấy chế độ xu hướng và độ dốc giá tăng",
    "QUANT_TREND_DOWN": "Thống kê cho thấy chế độ xu hướng và độ dốc giá giảm",
    "QUANT_REVERT_UP": "Giá thấp bất thường so với trung bình trong chế độ hồi quy",
    "QUANT_REVERT_DOWN": "Giá cao bất thường so với trung bình trong chế độ hồi quy",
    "QUANT_NO_REGIME": "Chưa xác định được chế độ thống kê",
    "QUANT_VOL_HIGH": "Biến động cao hơn mức thường lệ nên giảm độ tin cậy",
}

# Hướng, độ mạnh, mã lý do.
Judgement = tuple[Direction, float, str]


def judge_regime(
    *,
    hurst: float,
    slope: float,
    r2: float,
    z: float,
    stationary: bool,
    params: QuantParams,
) -> Judgement:
    """Tín hiệu theo chế độ; không thuộc chế độ nào thì `QUANT_NO_REGIME`."""
    if hurst > params.hurst_trend and slope != 0 and not math.isnan(r2):
        direction: Direction = 1 if slope > 0 else -1
        code = "QUANT_TREND_UP" if direction > 0 else "QUANT_TREND_DOWN"
        return direction, min(max(r2, 0.0), 1.0), code
    if hurst < params.hurst_revert and stationary and abs(z) >= params.z_entry:
        direction = 1 if z < 0 else -1
        code = "QUANT_REVERT_UP" if direction > 0 else "QUANT_REVERT_DOWN"
        return direction, min(abs(z) / (2 * params.z_entry), 1.0), code
    return 0, 0.0, "QUANT_NO_REGIME"


def _finite(value: float) -> float | None:
    return float(value) if math.isfinite(value) else None


@register_analyzer("quant")
class QuantAnalyzer:
    """Phương pháp định lượng: Hurst, ADF, hồi quy, z-score, biến động EWMA."""

    id = "quant"
    version = "1"
    Params = QuantParams
    REASON_CODES: ClassVar[Mapping[str, Direction]] = {
        "QUANT_TREND_UP": 1,
        "QUANT_TREND_DOWN": -1,
        "QUANT_REVERT_UP": 1,
        "QUANT_REVERT_DOWN": -1,
        "QUANT_NO_REGIME": 0,
        "QUANT_VOL_HIGH": 0,
    }

    def __init__(self, params: QuantParams) -> None:
        self.params = params
        self.requires = DataRequirements(
            indicators=("hurst", "linreg", "zscore", "ewma_vol"),
            min_sessions=params.min_sessions,
        )

    def analyze(self, ctx: AnalysisContext) -> Sequence[Signal]:
        params = self.params
        bars = ctx.bars
        close = bars["close"].to_numpy("float64")
        hurst = float(ctx.indicator("hurst", window=params.hurst_window)["hurst"].iloc[-1])
        line = ctx.indicator("linreg", window=params.regression_window).iloc[-1]
        z = float(ctx.indicator("zscore", window=params.zscore_window)["zscore"].iloc[-1])
        vol = ctx.indicator("ewma_vol", halflife=params.vol_halflife)["ewma_vol"].to_numpy(
            "float64"
        )
        statistic = adf_statistic(close[-params.adf_window :], params.adf_lags)
        stationary = is_stationary(statistic)
        direction, strength, code = judge_regime(
            hurst=hurst,
            slope=float(line["slope"]),
            r2=float(line["r2"]),
            z=z,
            stationary=stationary,
            params=params,
        )
        recent = vol[-_VOL_REFERENCE:]
        recent = recent[~np.isnan(recent)]
        high_vol = bool(len(recent) and recent[-1] >= params.vol_ratio_high * np.median(recent))
        confidence = params.base_confidence * (params.vol_penalty if high_vol else 1.0)
        if not direction or strength == 0:
            direction, strength, confidence = 0, 0.0, 0.0

        metadata: dict[str, Any] = {
            "hurst": _finite(hurst),
            "adf_stat": _finite(statistic),
            "adf_stationary": stationary,
            "zscore": _finite(z),
            "r2": _finite(float(line["r2"])),
            "vol_high": high_vol,
            "regime": code,
        }
        metadata |= self._relative(ctx)

        codes = [code, "QUANT_VOL_HIGH"] if high_vol else [code]
        shown = ("hurst", "zscore")
        values = {name: metadata[name] for name in shown if metadata[name] is not None}
        rationale = (
            tuple(Reason(code=item, text=_REASON_TEXTS[item], values=values) for item in codes)
            if direction
            else ()
        )
        return [
            Signal(
                symbol=ctx.symbol,
                as_of_date=ctx.as_of,
                analyzer_id=self.id,
                analyzer_version=self.version,
                horizon=horizon,
                direction=direction,
                strength=strength,
                confidence=confidence,
                rationale=rationale,
                metadata=dict(metadata),
            )
            for horizon in ctx.horizons
        ]

    def _relative(self, ctx: AnalysisContext) -> dict[str, Any]:
        """Sức mạnh tương đối so với chỉ số: chỉ ghi vào `metadata`."""
        index = ctx.index_bars
        if "symbol" in index.columns:
            index = index[index["symbol"] == self.params.benchmark]
        if index.empty:
            return {"rs": None, "benchmark_missing": True}
        joined = align_on_common_days(ctx.bars, index)
        strength = relative_strength(
            joined["close"].to_numpy("float64"),
            joined["other"].to_numpy("float64"),
            self.params.rs_sessions,
        )
        return {"rs": _finite(strength), "benchmark_missing": False}
