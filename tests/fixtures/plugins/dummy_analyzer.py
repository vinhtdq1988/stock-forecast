"""Phương pháp giả hợp lệ cho test mở rộng: luôn cho tín hiệu tăng kèm lý do."""

from collections.abc import Sequence

from pydantic import BaseModel, ConfigDict, Field

from stock_analysis.core.context import AnalysisContext
from stock_analysis.core.models import DataRequirements, Reason, Signal
from stock_analysis.registry import register_analyzer


class DummyParams(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    strength: float = Field(default=0.5, gt=0, le=1)


@register_analyzer("dummy")
class DummyAnalyzer:
    id = "dummy"
    version = "1"
    Params = DummyParams

    def __init__(self, params: DummyParams) -> None:
        self.params = params
        self.requires = DataRequirements(min_sessions=1)

    def analyze(self, ctx: AnalysisContext) -> Sequence[Signal]:
        close = float(ctx.bars["close"].iloc[-1])
        reason = Reason(code="DUMMY_UP", text="Phương pháp giả luôn báo tăng", values={"c": close})
        return [
            Signal(
                symbol=ctx.symbol,
                as_of_date=ctx.as_of,
                analyzer_id=self.id,
                analyzer_version=self.version,
                horizon=horizon,
                direction=1,
                strength=self.params.strength,
                confidence=1.0,
                rationale=(reason,),
            )
            for horizon in ctx.horizons
        ]
