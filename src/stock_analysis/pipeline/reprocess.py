"""Dựng lại dữ liệu từ kho thô, không gọi mạng (F2.02)."""

from collections.abc import Mapping, Sequence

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
    readers: Mapping[str, MarketDataSource] | None = None,
) -> IngestReport:
    """Chạy lại bước nạp, theo thứ tự thời điểm tải, không gọi mạng.

    Không có `readers`: chỉ dùng file của `source`. Có `readers` (nguồn theo `id`): dùng file của
    mọi nguồn trong đó, xen kẽ theo thời điểm tải, mỗi file đọc bằng đúng nguồn đã tạo ra nó
    (FR-021). File của nguồn không có trong `readers` bị bỏ qua.

    Giờ chốt dữ liệu được xét theo lúc tải từng file, nên kết quả không phụ thuộc ngày chạy.
    """
    started_at = clock.now()
    if readers is None:
        files = raw_store.list(source=source.id)
    else:
        files = [file for file in raw_store.list() if file.source in readers]
    report = load_file_sets(
        group_files(files),
        source=source,
        repository=repository,
        config=config,
        symbols=symbols,
        readers=readers,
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
