"""Phương pháp học máy `ml_trend` (spec 003, US2, FR-005–FR-007).

Phương pháp chỉ dùng mô hình đã học: chạy thật thì mô hình nằm trong trạng thái học đã duyệt, còn
backtest thì là mô hình của mốc học gần nhất trước đó. Khung chưa có mô hình thì không cho tín hiệu.
"""

from collections.abc import Mapping, Sequence
from typing import ClassVar

from stock_analysis.config.schema import MlTrendParams
from stock_analysis.core.context import AnalysisContext
from stock_analysis.core.linear_model import LinearModel, contributions, predict
from stock_analysis.core.ml_features import FEATURES, latest_features
from stock_analysis.core.models import DataRequirements, Direction, Probs, Reason, Signal
from stock_analysis.registry import register_analyzer

_THIRD = 1 / 3
_DIGITS = 6
# Vị trí của lớp trong vector (tăng, đi ngang, giảm) theo hướng.
_CLASS_OF: Mapping[Direction, int] = {1: 0, 0: 1, -1: 2}

_FACTOR_NAMES: Mapping[str, str] = {
    "return_5": "lợi suất 5 phiên",
    "return_20": "lợi suất 20 phiên",
    "return_60": "lợi suất 60 phiên",
    "gap_mean_20": "khoảng cách tới giá trung bình 20 phiên",
    "gap_mean_50": "khoảng cách tới giá trung bình 50 phiên",
    "range_position_20": "vị trí trong biên độ giá 20 phiên",
    "volatility_ratio": "biến động gần đây so với thường lệ",
    "volume_ratio": "khối lượng gần đây so với thường lệ",
    "index_return_20": "lợi suất 20 phiên của chỉ số",
    "relative_20": "sức mạnh so với chỉ số trong 20 phiên",
}


def _factor_code(name: str, direction: Direction) -> str:
    return f"ML_FACTOR_{name.upper()}_{'UP' if direction > 0 else 'DOWN'}"


@register_analyzer("ml_trend")
class MlTrendAnalyzer:
    """Hồi quy logistic ba lớp trên các đặc trưng giá, học định kỳ và phải được duyệt."""

    id = "ml_trend"
    version = "1"
    Params = MlTrendParams
    # Engine backtest đọc cờ này để biết phải huấn luyện mô hình trước khi tạo tín hiệu.
    needs_model: ClassVar[bool] = True
    REASON_CODES: ClassVar[Mapping[str, Direction]] = {
        "ML_TREND_UP": 1,
        "ML_TREND_DOWN": -1,
        **{_factor_code(name, 1): 1 for name in FEATURES},
        **{_factor_code(name, -1): -1 for name in FEATURES},
    }

    def __init__(self, params: MlTrendParams) -> None:
        self.params = params
        self.requires = DataRequirements(min_sessions=params.min_sessions)

    def analyze(self, ctx: AnalysisContext) -> Sequence[Signal]:
        models = {name: found for name in ctx.horizons if (found := ctx.model(name)) is not None}
        if not models:
            return []
        features = latest_features(ctx.bars, ctx.index_bars)
        if features is None:
            return []
        return [self._signal(ctx, name, model, features) for name, model in models.items()]

    def _signal(
        self, ctx: AnalysisContext, horizon: str, model: LinearModel, features: tuple[float, ...]
    ) -> Signal:
        up, side, down = predict(model, features)
        direction: Direction = 0
        if side < max(up, down) and abs(up - down) >= self.params.min_edge and up != down:
            direction = 1 if up > down else -1
        top = contributions(model, features, _CLASS_OF[direction])[: self.params.top_features]
        best = max(up, side, down)
        return Signal(
            symbol=ctx.symbol,
            as_of_date=ctx.as_of,
            analyzer_id=self.id,
            analyzer_version=self.version,
            horizon=horizon,
            direction=direction,
            strength=max(0.0, min(1.0, (best - _THIRD) / (1 - _THIRD))),
            confidence=best,
            probs=Probs(up=up, side=side, down=down),
            rationale=self._reasons(direction, up if direction > 0 else down, top),
            metadata={
                "model_cutoff": model.cutoff.isoformat(),
                "top_features": [[name, round(value, _DIGITS) + 0.0] for name, value in top],
            },
        )

    def _reasons(
        self, direction: Direction, chance: float, top: Sequence[tuple[str, float]]
    ) -> tuple[Reason, ...]:
        """Kết luận của mô hình rồi tới các yếu tố; yếu tố nói ngược mang mã của hướng ngược lại."""
        if direction == 0:
            return ()
        word = "tăng" if direction > 0 else "giảm"
        found = [
            Reason(
                code="ML_TREND_UP" if direction > 0 else "ML_TREND_DOWN",
                text=f"Mô hình học máy nghiêng về {word}",
                values={"chance": chance},
            )
        ]
        for name, value in top:
            if value == 0:
                continue
            toward: Direction = direction if value > 0 else (-1 if direction > 0 else 1)
            found.append(
                Reason(
                    code=_factor_code(name, toward),
                    text=f"Mô hình học máy: {_FACTOR_NAMES[name]} ủng hộ hướng "
                    f"{'tăng' if toward > 0 else 'giảm'}",
                    values={"score": abs(value)},
                )
            )
        return tuple(found)
