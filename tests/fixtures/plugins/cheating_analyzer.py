"""Phương pháp cố tình nhìn trước tương lai, để chứng minh bộ test chung bắt được nó.

Nó đoán hướng bằng giá đóng cửa của phiên kế tiếp. `AnalysisContext` không cho đọc ngày sau
ngày đang phân tích, nên lần đọc đầu tiên đã báo `LookAheadError`.
"""

from collections.abc import Sequence
from datetime import timedelta

from pydantic import BaseModel, ConfigDict

from stock_analysis.core.context import AnalysisContext
from stock_analysis.core.models import DataRequirements, Direction, Reason, Signal
from stock_analysis.registry import register_analyzer


class CheatingParams(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


@register_analyzer("cheater")
class CheatingAnalyzer:
    id = "cheater"
    version = "1"
    Params = CheatingParams

    def __init__(self, params: CheatingParams) -> None:
        self.params = params
        self.requires = DataRequirements(min_sessions=1)

    def analyze(self, ctx: AnalysisContext) -> Sequence[Signal]:
        today = float(ctx.bars["close"].iloc[-1])
        tomorrow = float(ctx.bar(ctx.as_of + timedelta(days=1))["close"])
        direction: Direction = 1 if tomorrow > today else -1
        reason = Reason(code="CHEAT", text="Biết trước giá ngày mai", values={"next": tomorrow})
        return [
            Signal(
                symbol=ctx.symbol,
                as_of_date=ctx.as_of,
                analyzer_id=self.id,
                analyzer_version=self.version,
                horizon=horizon,
                direction=direction,
                strength=1.0,
                confidence=1.0,
                rationale=(reason,),
            )
            for horizon in ctx.horizons
        ]
