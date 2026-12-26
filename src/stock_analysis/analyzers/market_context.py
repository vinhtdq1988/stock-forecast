"""Phương pháp bối cảnh thị trường `market_context` (F5.09, spec 003, FR-014).

Ba thành phần: xu hướng chỉ số, độ rộng toàn sàn và khối ngoại mua bán ròng tích lũy. Thiếu thành
phần nào thì bỏ thành phần đó và giảm độ tin cậy; thiếu cả ba thì không cho tín hiệu.
"""

from collections.abc import Mapping, Sequence
from typing import Any, ClassVar

from stock_analysis.config.schema import MarketContextParams
from stock_analysis.core.context import AnalysisContext
from stock_analysis.core.extra_data import side, vote
from stock_analysis.core.models import DataRequirements, Direction, Reason, Signal
from stock_analysis.registry import register_analyzer

_PARTS = 3
_DIGITS = 6
_REASONS: Mapping[tuple[str, Direction], tuple[str, str]] = {
    ("index", 1): ("MARKET_INDEX_UP", "Chỉ số chung nằm trên trung bình"),
    ("index", -1): ("MARKET_INDEX_DOWN", "Chỉ số chung nằm dưới trung bình"),
    ("breadth", 1): ("MARKET_BREADTH_UP", "Đa số mã trên toàn sàn tăng giá"),
    ("breadth", -1): ("MARKET_BREADTH_DOWN", "Đa số mã trên toàn sàn giảm giá"),
    ("foreign", 1): ("MARKET_FOREIGN_UP", "Khối ngoại mua ròng tích lũy"),
    ("foreign", -1): ("MARKET_FOREIGN_DOWN", "Khối ngoại bán ròng tích lũy"),
}


@register_analyzer("market_context")
class MarketContextAnalyzer:
    """Tín hiệu bối cảnh, giống nhau cho mọi khung."""

    id = "market_context"
    version = "1"
    Params = MarketContextParams
    # Nơi gọi đọc cờ này để biết phải nạp dữ liệu bổ sung vào ngữ cảnh.
    needs_extra_data: ClassVar[bool] = True
    REASON_CODES: ClassVar[Mapping[str, Direction]] = {
        code: direction for (_, direction), (code, _) in _REASONS.items()
    }

    def __init__(self, params: MarketContextParams) -> None:
        self.params = params
        self.requires = DataRequirements(min_sessions=params.min_sessions)

    def analyze(self, ctx: AnalysisContext) -> Sequence[Signal]:
        measured = {
            "index": (self._index(ctx), self.params.trend_band),
            "breadth": (self._breadth(ctx), self.params.breadth_edge),
            "foreign": (self._foreign(ctx), self.params.flow_ratio),
        }
        parts = {
            name: side(value, -limit, limit)
            for name, (value, limit) in measured.items()
            if value is not None
        }
        if not parts:
            return []
        direction, strength = vote(parts, self.params.min_score)
        confidence = self.params.base_confidence * len(parts) / _PARTS if direction else 0.0
        metadata: dict[str, Any] = {"parts": parts}
        for key, name in (
            ("index_gap", "index"),
            ("breadth_excess", "breadth"),
            ("foreign_ratio", "foreign"),
        ):
            value = measured[name][0]
            if value is not None:
                metadata[key] = round(value, _DIGITS)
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
                rationale=tuple(
                    Reason(code=code, text=text)
                    for name, value in parts.items()
                    if direction and value
                    for code, text in (_REASONS[name, value],)
                ),
                metadata=dict(metadata),
            )
            for horizon in ctx.horizons
        ]

    def _index(self, ctx: AnalysisContext) -> float | None:
        """Chênh lệch giữa chỉ số và trung bình của nó."""
        close = ctx.index_bars["close"].to_numpy("float64")[-self.params.trend_sessions :]
        if len(close) < self.params.trend_sessions:
            return None
        return float(close[-1] / close.mean() - 1)

    def _breadth(self, ctx: AnalysisContext) -> float | None:
        """Tỷ lệ mã tăng trong các mã có đổi giá, trừ 0,5; trung bình các phiên gần nhất."""
        recent = set(ctx.bars["date"].iloc[-self.params.breadth_sessions :].dt.date)
        shares = [
            item.advancing / (item.advancing + item.declining)
            for item in ctx.extra.breadth
            if item.day in recent
            and item.total >= self.params.min_breadth_symbols
            and item.advancing + item.declining > 0
        ]
        if len(shares) < self.params.min_coverage * self.params.breadth_sessions:
            return None
        return sum(shares) / len(shares) - 0.5

    def _foreign(self, ctx: AnalysisContext) -> float | None:
        """Giá trị ròng của khối ngoại trên giá trị giao dịch của cùng các phiên."""
        recent = ctx.bars.iloc[-self.params.flow_sessions :]
        traded = dict(zip(recent["date"].dt.date, recent["close"] * recent["volume"], strict=True))
        known = {
            item.day: item.foreign_net
            for item in ctx.extra.flows
            if item.day in traded and item.foreign_net is not None
        }
        total = float(sum(traded[day] for day in known))
        if len(known) < self.params.min_coverage * self.params.flow_sessions or total <= 0:
            return None
        return sum(known.values()) / total
