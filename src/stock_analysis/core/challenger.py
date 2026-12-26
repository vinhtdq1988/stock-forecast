"""Challenger chạy shadow và promotion (spec 003, US1).

Challenger và promotion bất biến; mở, đóng là sự kiện chỉ ghi thêm. Nhờ vậy luôn biết champion của
một phiên cũ, và chạy bù cho đúng mô hình của phiên đó. File này chỉ có kiểu dữ liệu và hàm thuần.
"""

from collections.abc import Iterable, Sequence
from datetime import date
from typing import Any, Literal

from pydantic import AwareDatetime, Field

from stock_analysis.core.models import Model

ChallengerEventKind = Literal["opened", "closed", "promoted"]


class Challenger(Model):
    """Một mô hình ứng viên, gắn với thí nghiệm đã đăng ký. `overlay` là nội dung file phủ."""

    model_spec_version: str = Field(min_length=1)
    experiment_id: str = Field(min_length=1)
    overlay: dict[str, Any]
    created_at: AwareDatetime

    @property
    def key(self) -> tuple[str, str]:
        return self.model_spec_version, self.experiment_id


class ChallengerEvent(Model):
    """Mở, đóng hoặc promotion một challenger. `event_id` do kho dữ liệu cấp."""

    event_id: int | None = None
    model_spec_version: str = Field(min_length=1)
    experiment_id: str = Field(min_length=1)
    kind: ChallengerEventKind
    actor: str = Field(min_length=1)
    at: AwareDatetime
    note: str = ""

    @property
    def key(self) -> tuple[str, str]:
        return self.model_spec_version, self.experiment_id


class ConditionResult(Model):
    """Kết quả một điều kiện promotion: đạt hay không, kèm lời giải thích và các số đã dùng."""

    name: str = Field(min_length=1)
    passed: bool
    detail: str = Field(min_length=1)
    values: dict[str, Any] = Field(default_factory=dict)


class Promotion(Model):
    """Một lần đổi champion, có hiệu lực từ phiên `effective_from`."""

    promotion_id: int | None = None
    old_spec: str = Field(min_length=1)
    new_spec: str = Field(min_length=1)
    experiment_id: str = Field(min_length=1)
    overlay: dict[str, Any]
    conditions: tuple[ConditionResult, ...]
    approver: str = Field(min_length=1)
    note: str = Field(min_length=1)
    at: AwareDatetime
    effective_from: date


def promotion_at(promotions: Sequence[Promotion], session: date) -> Promotion | None:
    """Promotion quyết định champion của `session`; `None` nghĩa là dùng cấu hình gốc.

    `promotions` theo thứ tự ghi; cùng phiên hiệu lực thì bản ghi sau thắng.
    """
    found: Promotion | None = None
    for item in promotions:
        if item.effective_from > session:
            continue
        if found is None or item.effective_from >= found.effective_from:
            found = item
    return found


def open_challengers(
    challengers: Iterable[Challenger], events: Iterable[ChallengerEvent]
) -> list[Challenger]:
    """Các challenger có sự kiện cuối là `opened`, theo thứ tự thêm."""
    last = {event.key: event.kind for event in events}
    return [item for item in challengers if last.get(item.key) == "opened"]
