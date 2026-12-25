"""Bộ đệm tín hiệu của bước `learn`: mỗi mã một file parquet trong `artifacts/cache/signals/`.

Thông tin để biết bản đệm còn dùng được nằm ngay trong metadata của file, nên không có cảnh hai file
lệch nhau. Ghi ra file tạm rồi đổi tên; file hỏng thì coi như chưa có.
"""

import json
import logging
import os
from datetime import date
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

from stock_analysis.core.ports import CachedSignals

logger = logging.getLogger(__name__)

_KEY = b"signal_cache"


class FileSignalCache:
    """Cài đặt `SignalCache` bằng file. Xóa thư mục này lúc nào cũng an toàn."""

    def __init__(self, directory: Path) -> None:
        self._directory = directory

    def _path(self, symbol: str) -> Path:
        return self._directory / f"{symbol}.parquet"

    def load(self, symbol: str) -> CachedSignals | None:
        """Bản đã lưu của mã; `None` khi chưa có hoặc không đọc được."""
        path = self._path(symbol)
        if not path.exists():
            return None
        try:
            table = pq.read_table(path)
            meta = json.loads(table.schema.metadata[_KEY])
            return CachedSignals(
                structure=meta["structure"],
                spans=tuple((first, last) for first, last in meta["spans"]),
                until=date.fromisoformat(meta["until"]),
                fingerprint=meta["fingerprint"],
                signals=table.to_pandas(),
            )
        except (OSError, pa.ArrowException, KeyError, TypeError, ValueError) as error:
            logger.warning(
                "bộ đệm tín hiệu của %s hỏng, sẽ tính lại: %s",
                symbol,
                error,
                extra={"event": "signal_cache_broken"},
            )
            return None

    def save(self, symbol: str, found: CachedSignals) -> None:
        """Ghi file tạm rồi đổi tên, để lần chạy bị ngắt không để lại file dở."""
        self._directory.mkdir(parents=True, exist_ok=True)
        meta = {
            "structure": found.structure,
            "spans": [list(span) for span in found.spans],
            "until": found.until.isoformat(),
            "fingerprint": found.fingerprint,
        }
        table = pa.Table.from_pandas(found.signals, preserve_index=False)
        table = table.replace_schema_metadata(
            {**(table.schema.metadata or {}), _KEY: json.dumps(meta).encode("utf-8")}
        )
        path = self._path(symbol)
        temporary = path.with_suffix(".tmp")
        pq.write_table(table, temporary)
        os.replace(temporary, path)
