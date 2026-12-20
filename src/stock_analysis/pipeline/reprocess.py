"""Dựng lại dữ liệu từ kho thô, không gọi mạng (F2.02)."""

from collections.abc import Sequence

from stock_analysis.config.schema import AppConfig
from stock_analysis.core.models import Trigger
from stock_analysis.core.ports import Clock, IngestRepository, MarketDataSource, RawStore
from stock_analysis.pipeline.ingest import (
    IngestReport,
    group_files,
    load_file_sets,
    record_runs,
)


def reprocess(
    *,
    source: MarketDataSource,
    raw_store: RawStore,
    repository: IngestRepository,
    config: AppConfig,
    clock: Clock,
    symbols: Sequence[str] | None = None,
    trigger: Trigger = "manual",
) -> IngestReport:
    """Chạy lại bước nạp cho mọi file của `source`, theo thứ tự thời điểm tải.

    Giờ chốt dữ liệu được xét theo lúc tải từng file, nên kết quả không phụ thuộc ngày chạy.
    """
    started_at = clock.now()
    files = raw_store.list(source=source.id)
    report = load_file_sets(
        group_files(files),
        source=source,
        repository=repository,
        config=config,
        symbols=symbols,
    )
    if not files:
        report.message = "Kho thô không có file nào của nguồn này."
    record_runs(
        report,
        repository=repository,
        step="reprocess",
        trigger=trigger,
        started_at=started_at,
        clock=clock,
    )
    return report
