"""Chạy các phương pháp cho một mã và một ngày (F5.01).

Phương pháp chưa đủ dữ liệu không cho tín hiệu. Phương pháp lỗi hoặc trả tín hiệu sai bị bỏ
qua, lỗi được ghi lại, và không làm hỏng phương pháp khác.
"""

import logging
from collections.abc import Sequence
from dataclasses import dataclass, field

from stock_analysis.core.context import AnalysisContext
from stock_analysis.core.models import Signal
from stock_analysis.core.ports import Analyzer

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class AnalyzerOutcome:
    """`skipped` và `errors` theo `id` phương pháp."""

    signals: tuple[Signal, ...] = ()
    skipped: dict[str, str] = field(default_factory=dict)
    errors: dict[str, str] = field(default_factory=dict)


def run_analyzers(analyzers: Sequence[Analyzer], ctx: AnalysisContext) -> AnalyzerOutcome:
    signals: list[Signal] = []
    skipped: dict[str, str] = {}
    errors: dict[str, str] = {}
    sessions = len(ctx.bars)
    for analyzer in analyzers:
        needed = analyzer.requires.min_sessions
        if sessions < needed:
            skipped[analyzer.id] = f"Chưa đủ dữ liệu: {sessions} phiên, cần {needed}"
            continue
        try:
            found = list(analyzer.analyze(ctx))
            _check(analyzer, ctx, found)
        except Exception as error:  # cô lập lỗi theo phương pháp
            logger.exception(
                "phương pháp %s lỗi ngày %s",
                analyzer.id,
                ctx.as_of,
                extra={"event": "analyzer_failed", "analyzer": analyzer.id},
            )
            errors[analyzer.id] = f"{type(error).__name__}: {error}"
            continue
        signals += found
    return AnalyzerOutcome(tuple(signals), skipped, errors)


def _check(analyzer: Analyzer, ctx: AnalysisContext, signals: Sequence[Signal]) -> None:
    expected = (ctx.symbol, ctx.as_of, analyzer.id, analyzer.version)
    horizons: set[str] = set()
    for signal in signals:
        if not isinstance(signal, Signal):
            raise TypeError(f"kết quả phải là Signal, nhận {type(signal).__name__}")
        about = (signal.symbol, signal.as_of_date, signal.analyzer_id, signal.analyzer_version)
        if about != expected:
            raise ValueError(f"tín hiệu nói về {about}, cần {expected}")
        if signal.horizon not in ctx.horizons:
            raise ValueError(f"khung “{signal.horizon}” không được yêu cầu")
        if signal.horizon in horizons:
            raise ValueError(f"hai tín hiệu cùng khung “{signal.horizon}”")
        horizons.add(signal.horizon)
