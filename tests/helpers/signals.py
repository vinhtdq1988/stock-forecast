"""Tín hiệu giả cho test phần tổng hợp."""

from datetime import date
from typing import Any

from stock_analysis.core.models import Direction, Probs, Reason, Signal

AS_OF = date(2024, 6, 28)


def signal(
    analyzer_id: str,
    direction: Direction = 0,
    strength: float = 0.0,
    confidence: float = 0.0,
    *,
    horizon: str = "h5",
    probs: tuple[float, float, float] | None = None,
    metadata: dict[str, Any] | None = None,
) -> Signal:
    """`probs` theo thứ tự tăng, đi ngang, giảm."""
    return Signal(
        symbol="MBB",
        as_of_date=AS_OF,
        analyzer_id=analyzer_id,
        analyzer_version="1",
        horizon=horizon,
        direction=direction,
        strength=strength,
        confidence=confidence,
        probs=None if probs is None else Probs(up=probs[0], side=probs[1], down=probs[2]),
        rationale=(Reason(code="TEST", text="lý do giả"),) if direction else (),
        metadata=metadata or {},
    )
