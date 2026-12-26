"""Các bước của pipeline hằng ngày và bước phụ cắm thêm (F9.01, FR-006).

Năm bước đầu (`ingest` đến `evaluate`) do `run_daily` làm. Các bước sau (`reconcile`, `monitor`,
`learn`, `report`) là bước phụ: lỗi của chúng được ghi lại nhưng không làm mất dự báo đã lưu.
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date
from typing import Literal

from stock_analysis.core.errors import ConfigError
from stock_analysis.core.models import Trigger
from stock_analysis.pipeline.challengers import ChallengerResult

# Thứ tự chuẩn của mọi bước.
STEP_ORDER: tuple[str, ...] = (
    "ingest",
    "quality",
    "adjust",
    "analyze",
    "evaluate",
    "reconcile",
    "monitor",
    "learn",
    "report",
)
# Các bước phụ chạy sau `evaluate`. `reconcile` đứng trước `monitor` để `monitor` đọc kết quả mới.
POST_STEP_NAMES: tuple[str, ...] = ("reconcile", "monitor", "learn", "report")


def parse_steps(text: str) -> tuple[str, ...]:
    """Đổi `"evaluate,monitor"` thành các bước theo thứ tự chuẩn, bỏ khoảng trắng và tên trùng.

    Tên lạ hoặc chuỗi rỗng thì báo `ConfigError` kèm danh sách tên hợp lệ.
    """
    names = [part.strip() for part in text.split(",") if part.strip()]
    valid = ", ".join(STEP_ORDER)
    if not names:
        raise ConfigError(f"Danh sách bước rỗng. Các bước hợp lệ: {valid}")
    unknown = sorted(set(names) - set(STEP_ORDER))
    if unknown:
        raise ConfigError(f"Không có bước {', '.join(unknown)}. Các bước hợp lệ: {valid}")
    return tuple(step for step in STEP_ORDER if step in names)


@dataclass(frozen=True)
class StepContext:
    """Những gì một bước phụ được biết về lần chạy đang diễn ra.

    `notify` là `False` khi chạy bù: bước nào gửi thông báo phải tôn trọng cờ này (FR-007).
    """

    session: date
    run_id: str
    trigger: Trigger
    notify: bool
    symbols: tuple[str, ...]
    # Kết quả các challenger của lần chạy này; rỗng khi không có challenger nào đang mở.
    challengers: tuple[ChallengerResult, ...] = ()


@dataclass(frozen=True)
class StepOutcome:
    """Kết quả của một bước phụ; `message` được ghi vào dòng `pipeline_runs`."""

    message: str = ""


@dataclass(frozen=True)
class PostStepResult:
    """Một bước phụ đã chạy: `ok`, hoặc `failed` kèm lý do ở `message`."""

    name: str
    status: Literal["ok", "failed"]
    message: str = ""


@dataclass(frozen=True)
class PostStep:
    """Một bước phụ: tên (một trong `POST_STEP_NAMES`) và hàm chạy."""

    name: str
    run: Callable[[StepContext], StepOutcome]


def ordered(post_steps: Sequence[PostStep]) -> list[PostStep]:
    """Các bước phụ theo thứ tự chuẩn; bước không có trong `STEP_ORDER` đứng cuối."""
    position = {name: index for index, name in enumerate(STEP_ORDER)}
    return sorted(post_steps, key=lambda step: position.get(step.name, len(position)))
