"""Suy ra sự kiện doanh nghiệp từ giá gốc và giá điều chỉnh của nguồn (research.md R6).

1. Với hai phiên liền nhau có ở cả hai file, hệ số của ngày sau bằng tỷ số (điều chỉnh / gốc)
   của phiên trước chia cho tỷ số của phiên sau.
2. Hệ số lệch khỏi 1 quá `min_change` thì ngày sau là ngày sự kiện.
3. Hệ số lấy từ file sớm nhất trong kho thô có thể hiện thay đổi đó, để file về sau không làm
   đổi kết quả cũ.

Đọc hai file lớn mất vài giây, và mỗi phiên lại có thêm hai file. Vì vậy các thay đổi tìm
được ở mỗi cặp file được nhớ lại trong `cache_dir`. Khóa nhớ gồm mã băm nội dung file, nên
xóa thư mục này không làm đổi kết quả.
"""

import hashlib
import json
import logging
from collections.abc import Sequence
from datetime import date, time
from pathlib import Path
from typing import Any

import pandas as pd

from stock_analysis.core.bar_merge import closed_sessions
from stock_analysis.core.models import ActionBatch, CorporateAction, RawFile, RawFileSet
from stock_analysis.core.ports import MarketDataSource, RawStore

logger = logging.getLogger(__name__)

# Tỷ số giữa hai giá xê dịch tối đa khoảng 0,004% do làm tròn; dưới mức này không cần nhớ.
_NOISE = 0.0001
_CACHE_FORMAT = 1


class InferredCorporateActions:
    """Nguồn sự kiện suy ra từ chênh lệch giữa giá gốc và giá điều chỉnh của CafeF (R6)."""

    id = "inferred_corporate_actions"

    def __init__(
        self,
        *,
        data_source: MarketDataSource,
        store: RawStore,
        min_change: float,
        cutoff: time,
        timezone: str,
        cache_dir: Path | None = None,
        reader_settings: str = "",
    ) -> None:
        self._source = data_source
        self._store = store
        self._min_change = min_change
        self._cutoff = cutoff
        self._timezone = timezone
        self._cache_dir = cache_dir
        # Cấu hình đọc file; đổi thì không dùng lại kết quả đã nhớ.
        self._reader_settings = reader_settings

    def load(self, symbols: Sequence[str]) -> ActionBatch:
        if not symbols:
            return ActionBatch()
        factors: dict[tuple[str, date], float] = {}
        warnings: list[str] = []
        for raw, adjusted in self._pairs():
            found = self._changes(raw, adjusted, sorted(symbols))
            warnings += [w for w in found["warnings"] if w not in warnings]
            for symbol, day, factor in found["changes"]:
                if abs(factor - 1) > self._min_change:
                    factors.setdefault((symbol, date.fromisoformat(day)), factor)
        actions = tuple(
            CorporateAction(
                symbol=symbol,
                ex_date=day,
                type="inferred",
                factor=factor,
                source=self._source.id,
            )
            for (symbol, day), factor in sorted(factors.items())
        )
        return ActionBatch(actions=actions, warnings=tuple(warnings))

    def _pairs(self) -> list[tuple[RawFile, RawFile]]:
        """Cặp file giá gốc và giá điều chỉnh cùng ngày dữ liệu, ngày sớm nhất trước."""
        by_day: dict[date, dict[str, list[RawFile]]] = {}
        for file in self._store.list(source=self._source.id):
            day = by_day.setdefault(file.file_date, {"raw": [], "adjusted": [], "index": []})
            day[file.dataset].append(file)
        pairs = []
        for _, files in sorted(by_day.items()):
            raw, adjusted = files["raw"], files["adjusted"]
            if not raw or not adjusted:
                continue
            # File được đăng lại thì ghép lần lượt; bên ít bản hơn dùng lại bản cuối.
            for position in range(max(len(raw), len(adjusted))):
                pairs.append(
                    (
                        raw[min(position, len(raw) - 1)],
                        adjusted[min(position, len(adjusted) - 1)],
                    )
                )
        return pairs

    def _changes(self, raw: RawFile, adjusted: RawFile, symbols: list[str]) -> dict[str, Any]:
        cached = self._cache_path(raw, adjusted, symbols)
        if cached is not None and cached.exists():
            try:
                result: dict[str, Any] = json.loads(cached.read_text(encoding="utf-8"))
                return result
            except (OSError, ValueError):
                logger.warning("file nhớ hỏng, đọc lại file gốc", extra={"path": str(cached)})
        result = self._read_changes(raw, adjusted, symbols)
        if cached is not None:
            cached.parent.mkdir(parents=True, exist_ok=True)
            temporary = cached.with_suffix(".tmp")
            temporary.write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
            temporary.replace(cached)
        return result

    def _cache_path(self, raw: RawFile, adjusted: RawFile, symbols: list[str]) -> Path | None:
        if self._cache_dir is None:
            return None
        key = [
            _CACHE_FORMAT,
            [(f.sha256, f.fetched_at.isoformat()) for f in (raw, adjusted)],
            symbols,
            self._cutoff.isoformat(),
            self._timezone,
            min(_NOISE, self._min_change),
            self._reader_settings,
        ]
        digest = hashlib.sha256(json.dumps(key).encode("utf-8")).hexdigest()[:32]
        return self._cache_dir / f"{digest}.json"

    def _read_changes(self, raw: RawFile, adjusted: RawFile, symbols: list[str]) -> dict[str, Any]:
        raw_batch = self._source.read_bars(RawFileSet(raw=raw), symbols)
        adjusted_batch = self._source.read_adjusted_bars(RawFileSet(adjusted=adjusted), symbols)
        floor = min(_NOISE, self._min_change)
        changes: list[tuple[str, str, float]] = []
        warnings: list[str] = []
        for symbol in symbols:
            errors = [
                batch.symbol_errors[symbol]
                for batch in (raw_batch, adjusted_batch)
                if symbol in batch.symbol_errors
            ]
            if errors:
                warnings.append(
                    f"{symbol}: không suy ra sự kiện từ file ngày {raw.file_date}: {errors[0]}"
                )
                continue
            sides = []
            for file, batch in ((raw, raw_batch), (adjusted, adjusted_batch)):
                bars, _ = closed_sessions(
                    batch.bars[batch.bars["symbol"] == symbol],
                    fetched_at=file.fetched_at,
                    cutoff=self._cutoff,
                    timezone=self._timezone,
                )
                sides.append(bars.loc[bars["close"] > 0, ["date", "close"]])
            both = pd.merge(*sides, on="date", suffixes=("_raw", "_adjusted")).sort_values("date")
            ratio = both["close_adjusted"] / both["close_raw"]
            factor = ratio.shift() / ratio
            moved = (factor - 1).abs() > floor
            changes += [
                (symbol, day.date().isoformat(), float(value))
                for day, value in zip(both["date"][moved], factor[moved], strict=True)
            ]
        return {"changes": changes, "warnings": warnings}
