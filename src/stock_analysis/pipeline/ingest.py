"""Nạp giá vào cơ sở dữ liệu (F1.03).

Mỗi mã là một transaction: lỗi của một mã không làm hỏng mã khác. Nạp lại cùng file không
tạo dòng trùng.
"""

import logging
import uuid
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
from typing import Literal
from zoneinfo import ZoneInfo

import pandas as pd

from stock_analysis.config.schema import AppConfig
from stock_analysis.core import run_context
from stock_analysis.core.bar_merge import closed_sessions, merge_bars
from stock_analysis.core.calendar import TradingCalendar
from stock_analysis.core.errors import ConfigError
from stock_analysis.core.models import (
    ALL_SYMBOLS,
    BarBatch,
    FetchResult,
    Instrument,
    RawFile,
    RawFileSet,
    RunRecord,
    RunStatus,
    Trigger,
)
from stock_analysis.core.ports import Clock, IngestRepository, MarketDataSource

logger = logging.getLogger(__name__)

ReportStatus = Literal["ok", "partial", "failed", "waiting"]
FetchStatus = Literal["ready", "not_published", "failed"]
# Tên tiếng Việt của từng loại file, để ghi phần còn thiếu khi nguồn dự phòng không có đủ.
_DATASET_NAMES = {"raw": "giá gốc", "adjusted": "giá điều chỉnh", "index": "chỉ số"}


@dataclass(frozen=True)
class FetchAttempt:
    """Một lần hỏi một nguồn: nguồn nào, kết quả gì, vì sao."""

    source_id: str
    status: FetchStatus
    reason: str | None = None


@dataclass(frozen=True)
class FallbackFetch:
    """Kết quả `fetch_with_fallback`: nguồn đã trả file (nếu có), kết quả và mọi lần thử."""

    source: MarketDataSource | None
    result: FetchResult
    attempts: tuple[FetchAttempt, ...]


def fetch_with_fallback(sources: Sequence[MarketDataSource], session: date) -> FallbackFetch:
    """Hỏi lần lượt các nguồn theo thứ tự cấu hình (FR-021).

    - `ready`: dừng và dùng nguồn đó.
    - `failed` hoặc nguồn tự ném lỗi: ghi lại rồi thử nguồn kế. Mọi nguồn lỗi thì kết quả là
      `failed`, kèm lý do của từng nguồn.
    - `not_published`: dừng và chờ, không sang nguồn kế. Nguồn chưa phát hành không phải nguồn
      hỏng, và nguồn dự phòng có thể có giá khác.
    """
    if not sources:
        raise ValueError("Cần ít nhất một nguồn để lấy dữ liệu")
    attempts: list[FetchAttempt] = []
    for source in sources:
        try:
            result = source.fetch(session)
        except Exception as error:  # nguồn lỗi bất ngờ cũng là `failed`, thử nguồn kế
            if len(sources) == 1:
                raise  # không có nguồn kế: giữ hành vi cũ, để lệnh báo lỗi thật
            logger.exception("nguồn lỗi", extra={"event": "fetch_raised", "source": source.id})
            result = FetchResult(status="failed", reason=f"{type(error).__name__}: {error}")
        attempts.append(FetchAttempt(source.id, result.status, result.reason))
        if result.status == "ready":
            return FallbackFetch(source, result, tuple(attempts))
        if result.status == "not_published":
            return FallbackFetch(None, result, tuple(attempts))
    if len(attempts) == 1:  # một nguồn duy nhất: giữ nguyên lý do như trước khi có dự phòng
        return FallbackFetch(
            None, FetchResult(status="failed", reason=attempts[0].reason), tuple(attempts)
        )
    reasons = "; ".join(f"{a.source_id}: {a.reason}" for a in attempts)
    return FallbackFetch(None, FetchResult(status="failed", reason=reasons), tuple(attempts))


@dataclass
class SymbolSummary:
    """Kết quả nạp của một mã hoặc một chỉ số."""

    symbol: str
    inserted: int = 0
    updated: int = 0
    unchanged: int = 0
    first_date: date | None = None
    last_date: date | None = None
    files: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def use_file(self, file: RawFile) -> None:
        if file.file_id not in self.files:
            self.files.append(file.file_id)

    def cover(self, days: pd.Series) -> None:
        """Mở rộng khoảng ngày đã có của mã."""
        if days.empty:
            return
        first, last = days.min().date(), days.max().date()
        self.first_date = first if self.first_date is None else min(first, self.first_date)
        self.last_date = last if self.last_date is None else max(last, self.last_date)


@dataclass
class IngestReport:
    """Tóm tắt bước nạp dữ liệu: từng mã, từng chỉ số và trạng thái nguồn."""

    symbols: list[SymbolSummary] = field(default_factory=list)
    indices: list[SymbolSummary] = field(default_factory=list)
    session: date | None = None
    # Trạng thái của cả bước khi không nạp được gì: đang chờ nguồn, hoặc lỗi nguồn.
    source_status: Literal["waiting", "failed"] | None = None
    message: str | None = None
    # Nguồn đã trả file, mọi lần thử, và phần thiếu của file (không phải lỗi).
    source_id: str | None = None
    attempts: tuple[FetchAttempt, ...] = ()
    notes: list[str] = field(default_factory=list)

    @property
    def items(self) -> list[SymbolSummary]:
        return [*self.symbols, *self.indices]

    @property
    def status(self) -> ReportStatus:
        if self.source_status is not None:
            return self.source_status
        failed = sum(1 for item in self.items if item.errors)
        if not failed:
            return "ok"
        return "failed" if failed == len(self.items) else "partial"


def selected_symbols(config: AppConfig, symbols: Sequence[str] | None) -> list[str]:
    """Danh sách mã cần xử lý; mã không có trong cấu hình là lỗi."""
    known = [item.symbol for item in config.universe.symbols]
    if symbols is None:
        return known
    unknown = sorted(set(symbols) - set(known))
    if unknown:
        raise ConfigError(
            f"Mã không có trong universe.symbols: {', '.join(unknown)}. "
            f"Các mã hợp lệ: {', '.join(known)}"
        )
    return [symbol for symbol in known if symbol in set(symbols)]


def group_files(files: Sequence[RawFile]) -> list[RawFileSet]:
    """Gom các file đứng liền nhau, cùng ngày dữ liệu và cùng nguồn, mỗi loại một file."""
    groups: list[dict[str, RawFile]] = []
    day: date | None = None
    origin: str | None = None
    for file in files:
        if (
            not groups
            or file.file_date != day
            or file.source != origin
            or file.dataset in groups[-1]
        ):
            groups.append({})
            day, origin = file.file_date, file.source
        groups[-1][file.dataset] = file
    return [RawFileSet.model_validate(group) for group in groups]


@dataclass(frozen=True)
class _Loader:
    source: MarketDataSource
    repository: IngestRepository
    config: AppConfig
    date_from: date | None
    date_to: date | None
    dry_run: bool

    def load(self, files: RawFileSet, report: IngestReport) -> None:
        """Nạp một bộ file vào các bản tóm tắt của `report`."""
        if not self.dry_run:
            for file in files.files():
                self.repository.save_raw_file(file)
        symbols = [item.symbol for item in report.symbols]
        codes = [item.symbol for item in report.indices]
        try:
            raw = self.source.read_bars(files, symbols)
            adjusted = self.source.read_adjusted_bars(files, symbols)
            index = self.source.read_index_bars(files, codes)
        except Exception as error:  # file hỏng: mọi mã của bộ file này đều lỗi
            logger.exception("không đọc được file", extra={"event": "read_failed"})
            for item in report.items:
                item.errors.append(str(error))
            return

        for item in report.symbols:
            if files.raw is None and files.adjusted is None:
                continue
            with run_context.scope(symbol=item.symbol):
                try:
                    self._load_symbol(item, files, raw, adjusted)
                except Exception as error:  # cô lập lỗi theo mã
                    logger.exception("không nạp được mã", extra={"event": "symbol_failed"})
                    item.errors.append(str(error))
        for item in report.indices:
            if files.index is None:
                continue
            with run_context.scope(symbol=item.symbol):
                try:
                    self._load_index(item, files.index, index)
                except Exception as error:  # cô lập lỗi theo chỉ số
                    logger.exception("không nạp được chỉ số", extra={"event": "index_failed"})
                    item.errors.append(str(error))

    def _load_symbol(
        self, item: SymbolSummary, files: RawFileSet, raw: BarBatch, adjusted: BarBatch
    ) -> None:
        symbol = item.symbol
        problems = [
            batch.symbol_errors[symbol]
            for batch in (raw, adjusted)
            if symbol in batch.symbol_errors
        ]
        if problems:
            item.errors += problems
            return

        prepared: dict[str, pd.DataFrame] = {}
        for file, batch in ((files.raw, raw), (files.adjusted, adjusted)):
            if file is None:
                continue
            bars = self._incoming(item, file, batch)
            if bars is None:
                return
            prepared[file.dataset] = bars

        stored = self._in_range(self.repository.load_bars(symbol))
        incoming = prepared.get("raw")
        if incoming is None:
            # Không có file giá gốc thì không thể nói phiên nào bị thiếu.
            nothing = stored.iloc[0:0]
            changes = merge_bars(nothing, nothing)
        else:
            changes = merge_bars(stored, incoming)
        if not self.dry_run:
            self.repository.save_symbol_prices(symbol, changes, prepared.get("adjusted"))

        item.inserted += len(changes.inserted)
        item.updated += len(changes.updated)
        item.unchanged += changes.unchanged
        item.warnings += changes.warnings
        item.cover(stored["date"])
        item.cover(changes.inserted["date"])

    def _incoming(self, item: SymbolSummary, file: RawFile, batch: BarBatch) -> pd.DataFrame | None:
        """Các dòng của mã được phép lưu; `None` khi file không dùng được cho mã này."""
        bars = batch.bars[batch.bars["symbol"] == item.symbol]
        rejected = [e for e in batch.row_errors if e.symbol == item.symbol]
        item.warnings += [f"Bỏ dòng {e.line} của file {e.dataset}: {e.reason}" for e in rejected]
        item.warnings += [w for w in batch.warnings if w.startswith(f"{item.symbol}:")]
        if bars.empty and not rejected:
            item.errors.append(
                f"File {file.dataset} ngày {file.file_date} không có dòng nào của mã"
            )
            return None
        item.use_file(file)

        bars, dropped = closed_sessions(
            bars,
            fetched_at=file.fetched_at,
            cutoff=self.config.market_rules.data_cutoff_time,
            timezone=self.config.market_rules.timezone,
        )
        if dropped:
            days = ", ".join(day.isoformat() for day in dropped)
            warning = f"Không lưu phiên tải về trước giờ chốt dữ liệu: {days}"
            if warning not in item.warnings:
                item.warnings.append(warning)
        elif file.dataset == "raw" and not (bars["date"] == pd.Timestamp(file.file_date)).any():
            item.warnings.append(f"File giá gốc không có giá ngày {file.file_date}")
        return self._in_range(bars)

    def _load_index(self, item: SymbolSummary, file: RawFile, batch: BarBatch) -> None:
        code = item.symbol
        if code in batch.symbol_errors:
            item.errors.append(batch.symbol_errors[code])
            return
        bars = batch.bars[batch.bars["symbol"] == code]
        if bars.empty:
            item.errors.append(f"File chỉ số ngày {file.file_date} không có {code}")
            return
        item.use_file(file)
        bars, _ = closed_sessions(
            bars,
            fetched_at=file.fetched_at,
            cutoff=self.config.market_rules.data_cutoff_time,
            timezone=self.config.market_rules.timezone,
        )
        bars = self._in_range(bars)
        if self.dry_run:
            stored = self.repository.load_index_bars(code)
            new = int((~bars["date"].isin(stored["date"])).sum())
            item.inserted += new
            item.unchanged += len(bars) - new
        else:
            count = self.repository.save_index_bars(code, bars)
            item.inserted += count.inserted
            item.updated += count.updated
            item.unchanged += count.unchanged
        item.cover(bars["date"])

    def _in_range(self, bars: pd.DataFrame) -> pd.DataFrame:
        if self.date_from is not None:
            bars = bars[bars["date"] >= pd.Timestamp(self.date_from)]
        if self.date_to is not None:
            bars = bars[bars["date"] <= pd.Timestamp(self.date_to)]
        return bars


def _instruments(config: AppConfig) -> list[Instrument]:
    return [Instrument.model_validate(item.model_dump()) for item in config.universe.symbols]


def load_file_sets(
    file_sets: Sequence[RawFileSet],
    *,
    source: MarketDataSource,
    repository: IngestRepository,
    config: AppConfig,
    symbols: Sequence[str] | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    dry_run: bool = False,
    readers: Mapping[str, MarketDataSource] | None = None,
) -> IngestReport:
    """Nạp lần lượt các bộ file đã có trong kho thô. Không ghi nhật ký chạy.

    Có `readers` (nguồn theo `id`) thì mỗi bộ file được đọc bằng nguồn đã tạo ra nó; thiếu bộ đọc
    của một nguồn là lỗi cấu hình. Không có thì `source` đọc tất cả, như trước.
    """
    report = IngestReport(
        symbols=[SymbolSummary(s) for s in selected_symbols(config, symbols)],
        indices=[SymbolSummary(code) for code in config.universe.indices],
    )
    if not dry_run:
        repository.save_instruments(_instruments(config))
    for files in file_sets:
        reader = source if readers is None else _reader_of(files, readers)
        _Loader(reader, repository, config, date_from, date_to, dry_run).load(files, report)
    return report


def _reader_of(files: RawFileSet, readers: Mapping[str, MarketDataSource]) -> MarketDataSource:
    """Nguồn đã tạo ra bộ file; các file của một bộ cùng một nguồn."""
    ids = sorted({file.source for file in files.files()})
    if len(ids) != 1:
        raise ConfigError(f"Bộ file lẫn nhiều nguồn: {', '.join(ids) or '(trống)'}")
    try:
        return readers[ids[0]]
    except KeyError:
        known = ", ".join(sorted(readers)) or "(không có)"
        raise ConfigError(
            f"Không có bộ đọc cho nguồn {ids[0]}; các nguồn đang bật: {known}"
        ) from None


def _provenance(report: IngestReport) -> list[str]:
    """Nguồn đã trả file và phần thiếu, để đọc lại từ `pipeline_runs`; rỗng khi chưa biết nguồn."""
    if report.source_id is None:
        return []
    return [f"nguồn: {report.source_id}", *report.notes]


def missing_notes(files: RawFileSet) -> list[str]:
    """Phần nguồn không có (giá điều chỉnh, chỉ số): ghi chú, không phải lỗi."""
    return [
        f"nguồn không có file {name}"
        for dataset, name in _DATASET_NAMES.items()
        if getattr(files, dataset) is None
    ]


def waiting_or_failed(
    found: FallbackFetch, *, selected: Sequence[str], config: AppConfig, session: date
) -> IngestReport:
    """Báo cáo cho trường hợp không có file nào để nạp: đang chờ nguồn, hoặc mọi nguồn lỗi."""
    return IngestReport(
        symbols=[SymbolSummary(s) for s in selected],
        indices=[SymbolSummary(code) for code in config.universe.indices],
        session=session,
        source_status="waiting" if found.result.status == "not_published" else "failed",
        message=found.result.reason,
        attempts=found.attempts,
    )


def load_fetched(
    found: FallbackFetch,
    sources: Sequence[MarketDataSource],
    *,
    repository: IngestRepository,
    config: AppConfig,
    symbols: Sequence[str],
    session: date,
) -> IngestReport:
    """Nạp bộ file của nguồn đã trả file (`found.source` khác `None`, `found.result.files` có)."""
    used, files = found.source, found.result.files
    if used is None or files is None:
        raise ValueError("Không có file nào để nạp")
    report = load_file_sets(
        [files],
        source=used,
        repository=repository,
        config=config,
        symbols=symbols,
        readers={source.id: source for source in sources},
    )
    report.session = session
    report.source_id = used.id
    report.attempts = found.attempts
    report.notes = missing_notes(files)
    return report


def record_runs(
    report: IngestReport,
    *,
    repository: IngestRepository,
    step: str,
    trigger: Trigger,
    started_at: datetime,
    clock: Clock,
) -> None:
    """Ghi một dòng `pipeline_runs` cho từng mã và chỉ số."""
    run_id = run_context.current().run_id or str(uuid.uuid4())
    finished_at = clock.now()
    provenance = _provenance(report)
    for item in report.items or [SymbolSummary(ALL_SYMBOLS)]:
        status: RunStatus = "failed" if item.errors else "ok"
        message = "; ".join([*item.errors, *provenance]) or None
        if report.source_status is not None:
            status, message = report.source_status, report.message
        repository.save_run(
            RunRecord(
                run_id=run_id,
                step=step,
                symbol=item.symbol,
                target_session=report.session,
                trigger=trigger,
                status=status,
                started_at=started_at,
                finished_at=finished_at,
                message=message,
            )
        )


def latest_session(clock: Clock, calendar: TradingCalendar, config: AppConfig) -> date:
    """Phiên gần nhất đã qua giờ chốt dữ liệu."""
    now = clock.now().astimezone(ZoneInfo(config.market_rules.timezone))
    today = now.date()
    if calendar.is_trading_day(today) and now.time() >= config.market_rules.data_cutoff_time:
        return today
    return calendar.previous_trading_day(today)


def run_ingest(
    *,
    source: MarketDataSource,
    repository: IngestRepository,
    config: AppConfig,
    clock: Clock,
    calendar: TradingCalendar,
    paths: Sequence[Path] | None,
    symbols: Sequence[str] | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    dry_run: bool = False,
    trigger: Trigger = "manual",
    fallbacks: Sequence[MarketDataSource] = (),
) -> IngestReport:
    """Lấy file (nạp tay từ `paths`, hoặc tải phiên gần nhất) rồi nạp và ghi nhật ký.

    `dry_run` cho biết sẽ thay đổi gì mà không ghi cơ sở dữ liệu. File tải về vẫn được giữ
    trong kho thô. Khi tải, nguồn chính `failed` thì thử lần lượt `fallbacks` (FR-021); file nạp
    tay luôn đi qua nguồn chính.
    """
    selected = selected_symbols(config, symbols)
    if date_from is not None and date_to is not None and date_from > date_to:
        raise ConfigError(f"--from {date_from} phải không sau --to {date_to}")
    started_at = clock.now()
    session: date | None
    failure: IngestReport | None = None
    used: FallbackFetch | None = None
    readers: Mapping[str, MarketDataSource] | None = None

    if paths:
        files = [source.add_file(path, store=not dry_run) for path in paths]
        files.sort(key=lambda f: f.file_date)
        session = files[-1].file_date
        file_sets = group_files(files)
    else:
        session = latest_session(clock, calendar, config)
        sources = [source, *fallbacks]
        found = fetch_with_fallback(sources, session)
        if found.source is not None and found.result.files is not None:
            file_sets = [found.result.files]
            readers = {item.id: item for item in sources}
            used = found
        else:
            file_sets = []
            failure = waiting_or_failed(found, selected=selected, config=config, session=session)

    report = failure or load_file_sets(
        file_sets,
        source=source if used is None or used.source is None else used.source,
        repository=repository,
        config=config,
        symbols=selected,
        date_from=date_from,
        date_to=date_to,
        dry_run=dry_run,
        readers=readers,
    )
    report.session = session
    if used is not None and used.source is not None and used.result.files is not None:
        report.source_id = used.source.id
        report.attempts = used.attempts
        report.notes = missing_notes(used.result.files)
    if not dry_run:
        record_runs(
            report,
            repository=repository,
            step="ingest",
            trigger=trigger,
            started_at=started_at,
            clock=clock,
        )
    return report
