"""Nạp, hợp nhất, lưu sự kiện doanh nghiệp rồi quy đổi phiên thiếu (F1.05, F3.03 bước 4).

`sa quality` và `sa adjust` đều gọi bước này ở đầu, nên chạy lệnh nào trước cũng thấy đủ sự
kiện và phiên quy đổi. Mỗi mã một transaction: lỗi của một mã không làm hỏng mã khác.
"""

import logging
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date
from functools import partial

import pandas as pd

from stock_analysis.config.schema import AppConfig
from stock_analysis.core import run_context
from stock_analysis.core.adjustment.actions_hash import actions_hash
from stock_analysis.core.adjustment.derive import AdjustedFile, derive_missing
from stock_analysis.core.adjustment.factors import ADJUSTMENT_VERSION
from stock_analysis.core.adjustment.merge import CONFLICT_PREFIX, merge_actions
from stock_analysis.core.bar_merge import VALUE_COLUMNS, BarChanges, closed_sessions
from stock_analysis.core.calendar import TradingCalendar
from stock_analysis.core.models import (
    ActionBatch,
    CorporateAction,
    Instrument,
    RawFile,
    RawFileSet,
)
from stock_analysis.core.ports import (
    ActionsRepository,
    Clock,
    CorporateActionSource,
    MarketDataSource,
    RawStore,
)

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ActionSources:
    """Các nguồn sự kiện và nơi lấy giá điều chỉnh để quy đổi.

    `external` là nguồn sự kiện của bên thứ hai (FR-022); `None` khi nguồn đang bật không có.
    """

    manual: CorporateActionSource
    inferred: CorporateActionSource
    data_source: MarketDataSource
    raw_store: RawStore
    external: CorporateActionSource | None = None


@dataclass
class SymbolActions:
    """Kết quả xử lý sự kiện doanh nghiệp của một mã."""

    symbol: str
    actions: tuple[CorporateAction, ...] = ()
    actions_hash: str = ""
    derived_inserted: int = 0
    derived_updated: int = 0
    error: str | None = None


@dataclass
class LoadedActions:
    """Kết quả xử lý sự kiện doanh nghiệp của mọi mã, kèm cảnh báo."""

    symbols: list[SymbolActions] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    conflicts: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


NO_EXTERNAL_NOTE = (
    "Ghi chú: nguồn không có sự kiện doanh nghiệp từ bên ngoài, "
    "nên chỉ dùng sự kiện nhập tay và suy ra."
)


def _hashes(
    batch: ActionBatch,
    config: AppConfig,
    symbols: Sequence[str],
    external: ActionBatch | None = None,
) -> dict[str, str]:
    settings = config.corporate_actions.model_dump(mode="json")
    return {
        symbol: actions_hash(
            symbol,
            batch.entries,
            settings=settings,
            adjustment_version=ADJUSTMENT_VERSION,
            external=None if external is None else external.actions,
        )
        for symbol in symbols
    }


def current_actions_hashes(
    manual: CorporateActionSource,
    config: AppConfig,
    symbols: Sequence[str],
    external: CorporateActionSource | None = None,
) -> dict[str, str]:
    """`actions_hash` theo file và cấu hình hiện tại, không đọc giá và không ghi gì.

    Bước dùng `external` khi `load_actions` cũng dùng nó, để hai mã băm khớp nhau.
    """
    return _hashes(
        manual.load(symbols),
        config,
        symbols,
        None if external is None else external.load(symbols),
    )


class _AdjustedFiles:
    """Đọc mỗi file giá điều chỉnh một lần cho mọi mã."""

    def __init__(self, sources: ActionSources, config: AppConfig, symbols: Sequence[str]) -> None:
        self._source = sources.data_source
        self._config = config
        self._symbols = list(symbols)
        self._read: dict[str, tuple[pd.DataFrame, dict[str, str]]] = {}
        self.files = sources.raw_store.list(source=self._source.id, dataset="adjusted")
        raw = sources.raw_store.list(source=self._source.id, dataset="raw")
        self.latest_raw = max((file.file_date for file in raw), default=None)

    def bars(self, file: RawFile, symbol: str) -> pd.DataFrame:
        if file.file_id not in self._read:
            batch = self._source.read_adjusted_bars(RawFileSet(adjusted=file), self._symbols)
            bars, _ = closed_sessions(
                batch.bars,
                fetched_at=file.fetched_at,
                cutoff=self._config.market_rules.data_cutoff_time,
                timezone=self._config.market_rules.timezone,
            )
            self._read[file.file_id] = (bars, batch.symbol_errors)
        bars, errors = self._read[file.file_id]
        if symbol in errors:
            raise ValueError(f"File giá điều chỉnh ngày {file.file_date}: {errors[symbol]}")
        return bars[bars["symbol"] == symbol]


def _derived_changes(
    symbol: str,
    actions: Sequence[CorporateAction],
    *,
    adjusted: _AdjustedFiles,
    source_id: str,
    repository: ActionsRepository,
    clock: Clock,
) -> BarChanges | None:
    """Phiên quy đổi cần thêm hoặc tính lại; đăng ký các file được dùng."""
    bars = repository.load_bars(symbol)
    real = bars[~bars["derived"]]
    if real.empty or adjusted.latest_raw is None:
        return None
    first: date = real["date"].min().date()
    listed = repository.load_source_adjusted(symbol, source_id)["date"]
    sessions = listed[
        (listed >= pd.Timestamp(first)) & (listed <= pd.Timestamp(adjusted.latest_raw))
    ]
    files = [
        AdjustedFile(file.file_date, partial(adjusted.bars, file, symbol))
        for file in adjusted.files
    ]
    computed = derive_missing(real, files, actions, set(sessions.dt.date))
    if computed.empty:
        return None

    new = computed.set_index("date", drop=False)
    stored = bars[bars["derived"]].set_index("date", drop=False)
    common = new.index.intersection(stored.index)
    differs = pd.Series(False, index=common)
    for column in (*VALUE_COLUMNS, "file_id"):
        differs |= stored.loc[common, column].to_numpy() != new.loc[common, column].to_numpy()
    changed = common[differs.to_numpy()]
    inserted = new.loc[new.index.difference(stored.index)].reset_index(drop=True)
    updated = new.loc[changed].reset_index(drop=True)
    history = (
        stored.loc[changed]
        .reset_index(drop=True)
        .assign(
            replaced_at=clock.now(),
            replaced_by_file_id=updated["file_id"],
            reason="derived_recomputed",
        )
    )

    used = set(inserted["file_id"]) | set(updated["file_id"])
    for file in adjusted.files:
        if file.file_id in used:
            repository.save_raw_file(file)
    return BarChanges(
        inserted=inserted,
        updated=updated,
        history=history,
        unchanged=len(common) - len(changed),
        missing=(),
        warnings=(),
    )


def load_actions(
    sources: ActionSources,
    *,
    repository: ActionsRepository,
    config: AppConfig,
    calendar: TradingCalendar,
    clock: Clock,
    symbols: Sequence[str],
    preview: bool = False,
) -> LoadedActions:
    """Danh sách sự kiện cuối cùng của từng mã.

    `preview` chỉ đọc file và hợp nhất: không đọc, không ghi cơ sở dữ liệu. File sự kiện
    không đọc được là lỗi cấu hình và làm dừng cả lệnh.
    """
    manual = sources.manual.load(symbols)
    inferred = (
        sources.inferred.load(symbols) if config.corporate_actions.infer_missing else ActionBatch()
    )
    external = None if sources.external is None else sources.external.load(symbols)
    merged = merge_actions(
        manual,
        inferred.actions,
        external=external,
        calendar=calendar,
        window_sessions=config.corporate_actions.match_window_sessions,
    )
    hashes = _hashes(manual, config, symbols, external)
    outside_warnings = () if external is None else external.warnings
    result = LoadedActions(
        warnings=[
            *inferred.warnings,
            *outside_warnings,
            *merged.warnings,
            *(CONFLICT_PREFIX + conflict for conflict in merged.conflicts),
        ],
        conflicts=list(merged.conflicts),
        notes=[NO_EXTERNAL_NOTE] if external is None else [],
    )
    for warning in result.warnings:
        logger.warning(warning, extra={"event": "action_warning"})
    for note in result.notes:
        logger.info(note, extra={"event": "no_external_actions"})

    adjusted: _AdjustedFiles | None = None
    if not preview:
        repository.save_instruments(
            [Instrument.model_validate(i.model_dump()) for i in config.universe.symbols]
        )
        adjusted = _AdjustedFiles(sources, config, symbols)

    for symbol in symbols:
        item = SymbolActions(
            symbol,
            actions=tuple(a for a in merged.actions if a.symbol == symbol),
            actions_hash=hashes[symbol],
        )
        result.symbols.append(item)
        if adjusted is None:
            continue
        with run_context.scope(symbol=symbol):
            try:
                changes = _derived_changes(
                    symbol,
                    item.actions,
                    adjusted=adjusted,
                    source_id=sources.data_source.id,
                    repository=repository,
                    clock=clock,
                )
                repository.save_symbol_actions(symbol, item.actions, changes)
            except Exception as error:  # cô lập lỗi theo mã
                logger.exception("không xử lý được sự kiện", extra={"event": "actions_failed"})
                item.error = str(error)
                continue
        if changes is not None:
            item.derived_inserted = len(changes.inserted)
            item.derived_updated = len(changes.updated)
    return result
