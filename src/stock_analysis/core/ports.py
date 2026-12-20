"""Giao diện mà lõi cần ở bên ngoài. Adapter cài đặt chúng; lõi không biết adapter nào."""

from collections.abc import Sequence
from datetime import date, datetime
from pathlib import Path
from typing import Protocol

import pandas as pd

from stock_analysis.core.bar_merge import BarChanges, UpsertCount
from stock_analysis.core.models import (
    ActionBatch,
    AdjustmentMismatch,
    BarBatch,
    ConfigVersion,
    CorporateAction,
    Dataset,
    FetchResult,
    Instrument,
    Origin,
    QualityIssue,
    RawFile,
    RawFileSet,
    RunRecord,
    RunStatus,
)


class Clock(Protocol):
    """Cho biết “bây giờ”. Lõi không gọi trực tiếp giờ hệ thống."""

    def now(self) -> datetime:
        """Thời điểm hiện tại, có múi giờ."""
        ...


class RunRepository(Protocol):
    """Nhật ký chạy và phiên bản cấu hình."""

    def save_run(self, record: RunRecord) -> None:
        """Thêm mới, hoặc cập nhật dòng có cùng `(run_id, step, symbol)`."""
        ...

    def get_run(self, run_id: str, step: str, symbol: str) -> RunRecord | None: ...

    def list_runs(
        self,
        *,
        run_id: str | None = None,
        step: str | None = None,
        symbol: str | None = None,
        status: RunStatus | None = None,
    ) -> Sequence[RunRecord]:
        """Các dòng khớp điều kiện, cũ nhất trước."""
        ...

    def save_config_version(self, version: ConfigVersion) -> bool:
        """Lưu nếu `config_version` chưa có. Trả đúng khi vừa thêm."""
        ...

    def get_config_version(self, config_version: str) -> ConfigVersion | None: ...


class MarketDataSource(Protocol):
    """Nguồn giá. Lấy file (`fetch`, `add_file`) tách khỏi đọc, để dựng lại không cần mạng."""

    id: str

    def fetch(self, session: date) -> FetchResult:
        """Đưa file mới của phiên vào kho thô, hoặc báo chưa có."""
        ...

    def add_file(self, path: Path, *, store: bool = True) -> RawFile:
        """Nhận một file nạp tay. `store=False` chỉ kiểm tra, không chép vào kho thô."""
        ...

    def read_bars(self, files: RawFileSet, symbols: Sequence[str]) -> BarBatch: ...

    def read_adjusted_bars(self, files: RawFileSet, symbols: Sequence[str]) -> BarBatch: ...

    def read_index_bars(self, files: RawFileSet, codes: Sequence[str]) -> BarBatch: ...


class RawStore(Protocol):
    """Kho file gốc: không bao giờ ghi đè, kiểm mã băm mỗi lần đọc."""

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
        """Lưu file; nội dung đã có thì trả lại bản cũ."""
        ...

    def describe(
        self,
        path: Path,
        *,
        source: str,
        dataset: Dataset,
        file_date: date,
        fetched_at: datetime,
    ) -> RawFile:
        """Thông tin của một file bên ngoài kho, không lưu gì."""
        ...

    def read(self, file: RawFile) -> bytes: ...

    def list(self, *, source: str | None = None, dataset: Dataset | None = None) -> list[RawFile]:
        """Các file đã lưu, theo thời điểm tải."""
        ...

    def earliest_covering(self, source: str, dataset: Dataset, session: date) -> RawFile | None:
        """File sớm nhất (theo ngày trên tên) có ngày cuối từ `session` trở đi."""
        ...

    def latest_covering(self, source: str, dataset: Dataset, session: date) -> RawFile | None: ...


class BarRepository(Protocol):
    """Danh sách mã, file gốc đã nạp và các bảng giá."""

    def save_instruments(self, instruments: Sequence[Instrument]) -> None: ...

    def load_instruments(self) -> list[Instrument]: ...

    def save_raw_file(self, file: RawFile) -> None:
        """Ghi nhận file gốc; file đã có thì giữ nguyên."""
        ...

    def load_raw_files(self) -> list[RawFile]: ...

    def load_bars(self, symbol: str) -> pd.DataFrame:
        """Giá gốc theo schema chuẩn kèm `file_id`, xếp theo ngày."""
        ...

    def save_symbol_prices(
        self, symbol: str, changes: BarChanges, adjusted: pd.DataFrame | None
    ) -> None:
        """Ghi giá gốc và giá điều chỉnh của nguồn cho một mã, trong một transaction."""
        ...

    def load_bar_history(self, symbol: str) -> pd.DataFrame: ...

    def load_source_adjusted(self, symbol: str, source: str) -> pd.DataFrame: ...

    def save_index_bars(self, code: str, bars: pd.DataFrame) -> UpsertCount: ...

    def load_index_bars(self, code: str) -> pd.DataFrame: ...


class IngestRepository(RunRepository, BarRepository, Protocol):
    """Những gì bước nạp và dựng lại dữ liệu cần: bảng giá và nhật ký chạy."""


class CorporateActionSource(Protocol):
    """Nguồn sự kiện doanh nghiệp: nhập tay, hoặc suy ra từ giá điều chỉnh của nguồn giá."""

    id: str

    def load(self, symbols: Sequence[str]) -> ActionBatch:
        """Sự kiện của các mã được hỏi. Mục hỏng được trả riêng, không làm dừng."""
        ...


class ActionRepository(Protocol):
    """Sự kiện doanh nghiệp, giá tự điều chỉnh và chỗ lệch so với nguồn."""

    def save_symbol_actions(
        self,
        symbol: str,
        actions: Sequence[CorporateAction],
        derived: BarChanges | None = None,
    ) -> None:
        """Thay toàn bộ sự kiện của mã và ghi phiên quy đổi, trong một transaction."""
        ...

    def load_actions(self, symbol: str) -> list[CorporateAction]: ...

    def save_symbol_adjustment(
        self,
        symbol: str,
        adjusted: pd.DataFrame,
        mismatches: Sequence[AdjustmentMismatch],
    ) -> None:
        """Thay giá điều chỉnh và chỗ lệch của mã, trong một transaction."""
        ...

    def load_adjusted_bars(self, symbol: str) -> pd.DataFrame: ...

    def load_mismatches(self, symbol: str) -> list[AdjustmentMismatch]: ...


class QualityRepository(Protocol):
    """Vấn đề chất lượng dữ liệu, mỗi lần chạy một bộ riêng."""

    def save_issues(self, issues: Sequence[QualityIssue]) -> None:
        """Lưu; `(run_id, symbol, date, rule)` đã có thì giữ dòng đầu."""
        ...

    def load_issues(
        self, *, run_id: str | None = None, symbol: str | None = None
    ) -> list[QualityIssue]: ...


class ActionsRepository(IngestRepository, ActionRepository, Protocol):
    """Những gì bước xử lý sự kiện và điều chỉnh giá cần."""


class QualityRunRepository(ActionsRepository, QualityRepository, Protocol):
    """Những gì bước kiểm tra chất lượng cần."""
