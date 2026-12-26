"""Nạp dữ liệu bổ sung mỗi phiên và đọc lại cho backtest (spec 003, US4, FR-013, FR-016).

Thiếu nguồn, nguồn lỗi hay thiếu ngày công bố chỉ mở cảnh báo `extra_data_missing`, không bao giờ
làm hỏng phiên: phương pháp cần dữ liệu này tự không cho tín hiệu.
"""

import logging
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from datetime import date, timedelta
from typing import Literal, Protocol

from stock_analysis.config.schema import ExtraDataConfig
from stock_analysis.core.extra_data import (
    ExtraBatch,
    ExtraData,
    QuarterReport,
    cut_extra,
    known_quarters,
)
from stock_analysis.core.ports import (
    AlertRepository,
    Clock,
    ExtraDataRepository,
    ExtraDataSource,
)

logger = logging.getLogger(__name__)

ALERT_SUBJECT = "extra_data"
# Cảnh báo chỉ nêu vài dòng đầu; phần còn lại nằm trong nhật ký.
_SHOWN = 5


class ExtraDataStore(ExtraDataRepository, AlertRepository, Protocol):
    """Kho dữ liệu bổ sung và cảnh báo."""


@dataclass(frozen=True)
class ExtraDataResult:
    """`off` là đang tắt; `missing` là không có dữ liệu nào; `partial` là có dòng bị bỏ."""

    status: Literal["off", "ok", "partial", "missing"]
    saved: int = 0
    message: str = ""


def load_extra(
    repository: ExtraDataRepository, symbols: Sequence[str], cutoff: date
) -> dict[str, ExtraData]:
    """Dữ liệu bổ sung của từng mã, cắt tại `cutoff` để backtest không đọc quá vùng được phép."""
    return {symbol: cut_extra(repository.load_extra_data(symbol), cutoff) for symbol in symbols}


def _dated_reports(
    batch: ExtraBatch, repository: ExtraDataRepository, today: date
) -> tuple[list[QuarterReport], list[str]]:
    """Các số liệu quý được lưu và lý do bỏ những số còn lại.

    Nguồn sửa số cũ mà không đổi ngày công bố thì bản sửa mang ngày hôm nay, vì trước hôm nay hệ
    thống chưa biết nó. Nhờ vậy phân tích của ngày cũ không đổi.
    """
    kept: list[QuarterReport] = []
    dropped: list[str] = []
    latest: dict[tuple[str, str], QuarterReport] = {}
    stored: set[QuarterReport] = set()
    for symbol in {item.symbol for item in batch.reports}:
        found = repository.load_extra_data(symbol).reports
        stored.update(found)
        for item in known_quarters(found):
            latest[symbol, item.quarter] = item
    # Nguồn có thể trả cả bản cũ lẫn bản sửa của một quý; xét bản cũ trước.
    for item in sorted(batch.reports, key=lambda one: one.report_date or date.min):
        if item in stored:
            continue
        if item.report_date is None:
            dropped.append(f"{item.symbol} {item.quarter}: không có ngày công bố nên không dùng")
            continue
        old = latest.get((item.symbol, item.quarter))
        if old is not None and old.report_date is not None:
            if (old.net_profit, old.equity) == (item.net_profit, item.equity):
                continue
            if item.report_date <= old.report_date:
                if today <= old.report_date:
                    dropped.append(f"{item.symbol} {item.quarter}: số bị sửa lần nữa trong ngày")
                    continue
                item = replace(item, report_date=today)
        kept.append(item)
        latest[item.symbol, item.quarter] = item
    return kept, dropped


def _fetch(
    source: ExtraDataSource,
    repository: ExtraDataRepository,
    *,
    symbols: Sequence[str],
    start: date,
    session: date,
    clock: Clock,
) -> ExtraDataResult:
    batch = source.fetch(symbols, start, session)
    now = clock.now()
    reports, dropped = _dated_reports(batch, repository, now.date())
    problems = [*batch.problems, *dropped]
    if not (batch.flows or batch.breadth or batch.reports):
        text = f"Nguồn {source.id} không có dữ liệu bổ sung"
        return ExtraDataResult("missing", message="; ".join([text, *problems[:_SHOWN]]))
    saved = repository.save_extra_data(
        replace(batch, reports=tuple(reports)), source=source.id, at=now
    )
    if not problems:
        return ExtraDataResult("ok", saved)
    logger.warning(
        "bỏ %d dòng dữ liệu bổ sung: %s",
        len(problems),
        "; ".join(problems),
        extra={"event": "extra_data_dropped"},
    )
    more = f"; và {len(problems) - _SHOWN} dòng khác" if len(problems) > _SHOWN else ""
    return ExtraDataResult("partial", saved, "; ".join(problems[:_SHOWN]) + more)


def run_extra_data(
    settings: ExtraDataConfig,
    *,
    build: Callable[[], ExtraDataSource | None],
    repository: ExtraDataStore,
    clock: Clock,
    symbols: Sequence[str],
    session: date,
) -> ExtraDataResult:
    """Nạp dữ liệu của `lookback_days` ngày gần nhất. Lỗi của nguồn không bao giờ được ném tiếp.

    `build` dựng nguồn, trả `None` khi chưa cấu hình nguồn nào; không được gọi khi đang tắt.
    """
    if not settings.enabled:
        return ExtraDataResult("off")
    try:
        source = build()
        if source is None:
            result = ExtraDataResult(
                "missing", message="Chưa có nguồn nào cung cấp dữ liệu bổ sung"
            )
        else:
            result = _fetch(
                source,
                repository,
                symbols=symbols,
                start=session - timedelta(days=settings.lookback_days),
                session=session,
                clock=clock,
            )
    except Exception as error:  # nguồn phụ lỗi không được làm hỏng phiên
        logger.exception("không nạp được dữ liệu bổ sung", extra={"event": "extra_data_failed"})
        result = ExtraDataResult("missing", message=f"{type(error).__name__}: {error}")
    if result.status == "ok":
        repository.resolve_alerts("extra_data_missing", [ALERT_SUBJECT], at=clock.now())
    else:
        repository.raise_alert("extra_data_missing", ALERT_SUBJECT, result.message, at=clock.now())
    return result
