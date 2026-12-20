"""Kiểu dữ liệu dùng chung giữa lõi và adapter. Mọi model bất biến."""

import datetime as dt
import uuid
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date
from typing import Annotated, Any, Literal, Self

import pandas as pd
from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)

Trigger = Literal["manual", "auto"]
RunStatus = Literal["ok", "skipped", "waiting", "failed"]
# `symbol` của các bước không theo mã.
ALL_SYMBOLS = "*"
# Chỉ hai bước này xử lý danh sách sự kiện nên mới có `actions_hash`.
STEPS_WITH_ACTIONS_HASH = ("quality", "adjust")

Dataset = Literal["raw", "adjusted", "index"]
Origin = Literal["download", "manual"]
InstrumentStatus = Literal["active", "suspended"]

Severity = Literal["ERROR", "WARN", "INFO"]
# Danh sách quy tắc ở `features.md` F3.02.
QualityRule = Literal[
    "Q_OHLC_ORDER",
    "Q_NON_NEGATIVE",
    "Q_DUPLICATE",
    "Q_ORDER",
    "Q_MISSING_DAY",
    "Q_FILE_DATE_GAP",
    "Q_DERIVED",
    "Q_INFERRED_ACTION",
    "Q_EXTRA_DAY",
    "Q_PRICE_JUMP",
    "Q_ZERO_VOLUME",
    "Q_STALE",
    "Q_INSUFFICIENT",
]

ActionType = Literal[
    "cash_dividend", "stock_dividend", "bonus_share", "split", "rights_issue", "inferred"
]
# Các trường số mỗi loại sự kiện phải có; trường số khác phải để trống.
ACTION_FIELDS: dict[str, tuple[str, ...]] = {
    "cash_dividend": ("amount",),
    "stock_dividend": ("ratio",),
    "bonus_share": ("ratio",),
    "split": ("ratio",),
    "rights_issue": ("ratio", "price"),
    "inferred": ("factor",),
}
# Nguồn của sự kiện người dùng nhập; các nguồn khác là id của nguồn giá.
MANUAL_SOURCE = "manual"
MismatchKind = Literal["missing_day", "price_mismatch", "inferred"]
# `strict` để chuỗi và đúng/sai không tự đổi thành số.
_Positive = Annotated[float, Field(gt=0, strict=True, allow_inf_nan=False)]


class Model(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class RunRecord(Model):
    """Một dòng của `pipeline_runs`: một bước, cho một mã, trong một lần chạy."""

    run_id: str
    step: str = Field(min_length=1)
    symbol: str = Field(default=ALL_SYMBOLS, min_length=1)
    target_session: date | None = None
    trigger: Trigger
    status: RunStatus
    started_at: AwareDatetime
    finished_at: AwareDatetime | None = None
    message: str | None = None
    actions_hash: str | None = None

    @field_validator("run_id")
    @classmethod
    def _is_uuid(cls, value: str) -> str:
        uuid.UUID(value)
        return value

    @model_validator(mode="after")
    def _actions_hash_only_for_action_steps(self) -> Self:
        if self.actions_hash is not None and self.step not in STEPS_WITH_ACTIONS_HASH:
            raise ValueError("actions_hash chỉ có ở bước quality và adjust")
        return self


class ConfigVersion(Model):
    """Bản chụp cấu hình, lưu lần đầu gặp `config_version`."""

    config_version: str = Field(min_length=1)
    model_spec_version: str = Field(min_length=1)
    snapshot: dict[str, Any]
    first_seen_at: AwareDatetime


class RawFile(Model):
    """Một file gốc đã nhận. Thông tin này cũng nằm trong `.meta.json` cạnh file."""

    file_id: str = Field(min_length=1)
    source: str = Field(min_length=1)
    dataset: Dataset
    file_date: date
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    path: str = Field(min_length=1)
    size_bytes: int = Field(ge=0)
    fetched_at: AwareDatetime
    origin: Origin
    # Header `Last-Modified` của máy chủ, để biết file có được đăng lại không.
    last_modified: str | None = None


class RawFileSet(Model):
    """Các file của cùng một ngày dữ liệu. File nào không có thì để trống."""

    raw: RawFile | None = None
    adjusted: RawFile | None = None
    index: RawFile | None = None

    def files(self) -> tuple[RawFile, ...]:
        return tuple(f for f in (self.raw, self.adjusted, self.index) if f is not None)


class FetchResult(Model):
    """Kết quả lấy dữ liệu một phiên: đã sẵn sàng, chưa phát hành, hoặc lỗi kèm lý do."""

    status: Literal["ready", "not_published", "failed"]
    files: RawFileSet | None = None
    reason: str | None = None

    @model_validator(mode="after")
    def _fields_match_status(self) -> Self:
        if self.status == "ready" and self.files is None:
            raise ValueError("kết quả ready phải có file")
        if self.status == "failed" and not self.reason:
            raise ValueError("kết quả failed phải có lý do")
        return self


class RowError(Model):
    """Một dòng hỏng trong file nguồn."""

    dataset: Dataset
    line: int = Field(ge=1)
    symbol: str | None = None
    value: str
    reason: str


@dataclass(frozen=True)
class BarBatch:
    """Giá đọc được từ một file.

    `bars` theo schema chuẩn (`core/bars.py`) kèm cột `file_id`. Mã có trong `symbol_errors`
    không có dòng nào trong `bars`.
    """

    bars: pd.DataFrame
    row_errors: tuple[RowError, ...] = ()
    symbol_errors: dict[str, str] = field(default_factory=dict)
    warnings: tuple[str, ...] = ()


class Instrument(Model):
    """Một mã trong danh sách theo dõi."""

    symbol: str = Field(min_length=1)
    exchange: str = Field(min_length=1)
    name: str = ""
    sector: str = Field(min_length=1)
    is_vn30: bool = False
    suspended_from: date | None = None

    @property
    def status(self) -> InstrumentStatus:
        return "active" if self.suspended_from is None else "suspended"


class QualityIssue(Model):
    """Một vi phạm quy tắc chất lượng (`data_quality_issues`).

    Quy tắc trong lõi không biết lần chạy nào, nên `run_id` được điền khi lưu. `issue_id` do
    kho dữ liệu cấp.
    """

    issue_id: int | None = None
    run_id: str | None = None
    symbol: str = Field(min_length=1)
    date: dt.date
    rule: QualityRule
    severity: Severity
    value: str | None = None
    message: str = Field(min_length=1)


class CorporateAction(Model):
    """Một sự kiện doanh nghiệp. `ratio` là số cổ phiếu nhận thêm trên mỗi cổ phiếu đang có."""

    symbol: str = Field(min_length=1)
    ex_date: date
    type: ActionType
    ratio: _Positive | None = None
    amount: _Positive | None = None
    price: _Positive | None = None
    factor: _Positive | None = None
    source: str = Field(min_length=1)
    source_ref: str | None = None
    verified: bool = False
    seq: int = Field(default=1, ge=1)

    @model_validator(mode="after")
    def _fields_match_type(self) -> Self:
        needed = ACTION_FIELDS[self.type]
        for name in ("ratio", "amount", "price", "factor"):
            present = getattr(self, name) is not None
            if present != (name in needed):
                problem = "thiếu" if name in needed else "không dùng"
                raise ValueError(f"{self.type} {problem} {name}")
        if self.type == "inferred" and self.source == MANUAL_SOURCE:
            raise ValueError("người dùng không nhập loại inferred")
        if self.verified and not (self.source == MANUAL_SOURCE and self.source_ref):
            raise ValueError("chỉ sự kiện nhập tay có source_ref mới được xác minh")
        return self


class RejectedEntry(Model):
    """Một mục nhập tay không dùng được. `ex_date` trống khi không đọc ra ngày."""

    symbol: str | None = None
    ex_date: date | None = None
    reason: str


@dataclass(frozen=True)
class ActionBatch:
    """Kết quả của một nguồn sự kiện.

    `entries` là các mục nhập tay đúng như đọc từ file, kể cả mục hỏng, để tính `actions_hash`.
    """

    actions: tuple[CorporateAction, ...] = ()
    rejected: tuple[RejectedEntry, ...] = ()
    entries: tuple[Mapping[str, Any], ...] = ()
    warnings: tuple[str, ...] = ()


class AdjustmentMismatch(Model):
    """Một chỗ giá tự điều chỉnh khác giá điều chỉnh của nguồn (`adjustment_mismatches`)."""

    symbol: str = Field(min_length=1)
    change_date: date
    kind: MismatchKind
    own_factor: float | None = None
    source_factor: float | None = None
    affected_sessions: int = Field(ge=0)
    explanation: str | None = None
