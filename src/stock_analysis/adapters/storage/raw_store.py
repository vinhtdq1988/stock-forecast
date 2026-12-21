"""Kho file gốc trên đĩa (F2.02).

Bố cục: `{raw_dir}/{source}/{yyyymmdd}/{16 ký tự đầu của sha256}_{tên file gốc}`, kèm
`.meta.json` cạnh mỗi file. Danh mục đọc từ các file `.meta.json`, nên mất cơ sở dữ liệu vẫn
dựng lại được.
"""

import hashlib
import os
from collections.abc import Sequence
from datetime import date, datetime
from pathlib import Path

from stock_analysis.core.errors import SourceDataError
from stock_analysis.core.models import Dataset, Origin, RawFile

META_SUFFIX = ".meta.json"
_PREFIX_LENGTH = 16


def _write_atomically(path: Path, content: bytes) -> None:
    """Ghi file tạm rồi đổi tên, để không bao giờ có file dở mang tên thật."""
    temporary = path.with_name(f"{path.name}.tmp")
    try:
        with temporary.open("wb") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


class FileRawStore:
    """Kho file thô: ghi nguyên bản, không ghi đè, kiểm mã băm mỗi lần đọc."""

    def __init__(self, root: Path) -> None:
        self.root = root

    def add(
        self,
        *,
        source: str,
        dataset: Dataset,
        file_date: date,
        file_name: str,
        content: bytes,
        fetched_at: datetime,
        origin: Origin,
        last_modified: str | None = None,
    ) -> RawFile:
        digest = hashlib.sha256(content).hexdigest()
        for known in self.list(source=source, dataset=dataset):
            if known.sha256 == digest:
                return known

        directory = self.root / source / f"{file_date:%Y%m%d}"
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / f"{digest[:_PREFIX_LENGTH]}_{file_name}"
        # File mang cùng tên chỉ tới đây khi thuộc loại khác, vì cùng loại đã trả về ở trên.
        if path.with_name(path.name + META_SUFFIX).exists():
            raise SourceDataError(f"Không ghi đè file gốc đã lưu: {path}")
        record = RawFile(
            file_id=f"{source}:{dataset}:{digest[:_PREFIX_LENGTH]}",
            source=source,
            dataset=dataset,
            file_date=file_date,
            sha256=digest,
            path=path.as_posix(),
            size_bytes=len(content),
            fetched_at=fetched_at,
            origin=origin,
            last_modified=last_modified,
        )
        _write_atomically(path, content)
        try:
            meta = record.model_dump_json(indent=2).encode("utf-8")
            _write_atomically(path.with_name(path.name + META_SUFFIX), meta)
        except OSError:
            path.unlink(missing_ok=True)
            raise
        return record

    def describe(
        self,
        path: Path,
        *,
        source: str,
        dataset: Dataset,
        file_date: date,
        fetched_at: datetime,
    ) -> RawFile:
        content = path.read_bytes()
        digest = hashlib.sha256(content).hexdigest()
        return RawFile(
            file_id=f"{source}:{dataset}:{digest[:_PREFIX_LENGTH]}",
            source=source,
            dataset=dataset,
            file_date=file_date,
            sha256=digest,
            path=path.as_posix(),
            size_bytes=len(content),
            fetched_at=fetched_at,
            origin="manual",
        )

    def read(self, file: RawFile) -> bytes:
        try:
            content = Path(file.path).read_bytes()
        except OSError as error:
            raise SourceDataError(f"Không đọc được file gốc {file.path}: {error}") from error
        if hashlib.sha256(content).hexdigest() != file.sha256:
            raise SourceDataError(f"File gốc bị hỏng, mã băm không khớp: {file.path}")
        return content

    def list(self, *, source: str | None = None, dataset: Dataset | None = None) -> list[RawFile]:
        found = []
        for meta in self.root.glob(f"*/*/*{META_SUFFIX}"):
            record = RawFile.model_validate_json(meta.read_text(encoding="utf-8"))
            if source in (None, record.source) and dataset in (None, record.dataset):
                found.append(record)
        return sorted(found, key=lambda f: (f.fetched_at, f.file_date, f.dataset, f.sha256))

    def earliest_covering(self, source: str, dataset: Dataset, session: date) -> RawFile | None:
        covering = self._covering(source, dataset, session)
        return covering[0] if covering else None

    def latest_covering(self, source: str, dataset: Dataset, session: date) -> RawFile | None:
        covering = self._covering(source, dataset, session)
        return covering[-1] if covering else None

    def _covering(self, source: str, dataset: Dataset, session: date) -> Sequence[RawFile]:
        files = [f for f in self.list(source=source, dataset=dataset) if f.file_date >= session]
        return sorted(files, key=lambda f: (f.file_date, f.fetched_at))
