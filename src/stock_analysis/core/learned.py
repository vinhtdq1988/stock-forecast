"""Trạng thái học: trọng số và bộ hiệu chỉnh xác suất đã học, cùng nhật ký duyệt (US6).

Trạng thái bất biến; duyệt, từ chối, thay thế, khôi phục là các sự kiện chỉ ghi thêm. Nhờ vậy biết
được bản nào có hiệu lực tại một thời điểm cũ, và chạy bù cho đúng kết quả của ngày đó. File này chỉ
có hàm thuần. Quy tắc ở `contracts/learning.md` và `contracts/monitoring.md`.
"""

import math
from collections.abc import Iterable, Sequence
from datetime import date, datetime
from typing import Annotated, Any, Literal

from pydantic import AwareDatetime, Field

from stock_analysis.core.models import Model

# Xác suất nhỏ hơn mức này được nâng lên trước khi lấy log.
MIN_PROBABILITY = 1e-6
# Người ghi sự kiện khi hệ thống tự làm.
SYSTEM_ACTOR = "system"

_Finite = Annotated[float, Field(allow_inf_nan=False)]
_Weight = Annotated[float, Field(ge=0, allow_inf_nan=False)]

StateEventKind = Literal["created", "approved", "rejected", "superseded", "restored"]
StateStatus = Literal["pending", "active", "superseded", "rejected"]
GuardStatus = Literal["passed", "failed", "insufficient"]
MonitorEventKind = Literal["measure", "data_revised", "drift_anomaly", "learn_checked"]
_ACTIVATING: tuple[StateEventKind, ...] = ("approved", "restored")


class Calibration(Model):
    """Bộ hiệu chỉnh `softmax(log p / temperature + b)`; độ lệch của lớp đi ngang luôn bằng 0."""

    temperature: Annotated[float, Field(gt=0, allow_inf_nan=False)]
    bias_up: _Finite = 0.0
    bias_down: _Finite = 0.0


class LearnedParams(Model):
    """Tham số đã học của một khung. `calibration` trống nghĩa là chưa hiệu chỉnh."""

    weights: dict[str, _Weight]
    calibration: Calibration | None = None
    skills: dict[str, _Finite | None] = Field(default_factory=dict)
    n_samples: int = Field(default=0, ge=0)
    n_effective: _Weight = 0.0
    notes: tuple[str, ...] = ()


class GuardResult(Model):
    """Kết quả một rào chắn của một khung. Thiếu mẫu là `insufficient`, không phải `failed`."""

    horizon: str
    name: str
    status: GuardStatus
    value: _Finite | None = None
    limit: _Finite | None = None
    detail: str = ""


class LearnedState(Model):
    """Một trạng thái học (`learned_states`). `cutoff` là mốc học T."""

    state_id: str = Field(min_length=1)
    model_spec_version: str = Field(min_length=1)
    parent_id: str | None = None
    cutoff: date
    params: dict[str, LearnedParams]
    guards: tuple[GuardResult, ...] = ()
    data_fingerprint: str = Field(min_length=1)
    n_samples: int = Field(ge=0)
    run_id: str = Field(min_length=1)
    code_version: str = Field(min_length=1)
    created_at: AwareDatetime


class StateEvent(Model):
    """Một sự kiện của trạng thái học. `event_id` do kho dữ liệu cấp và cho biết thứ tự ghi."""

    event_id: int | None = None
    state_id: str = Field(min_length=1)
    kind: StateEventKind
    actor: str = Field(min_length=1)
    at: AwareDatetime
    note: str = ""


class DriftReference(Model):
    """Phân phối tham chiếu và ngưỡng của từng số đo drift (`drift_references`)."""

    reference_id: int | None = None
    model_spec_version: str = Field(min_length=1)
    date_from: date
    date_to: date
    payload: dict[str, Any]
    created_at: AwareDatetime


class MonitorEvent(Model):
    """Số đo của một phiên, hoặc một sự kiện giám sát (`monitor_events`)."""

    event_id: int | None = None
    kind: MonitorEventKind
    key: str = Field(min_length=1)
    session: date
    payload: dict[str, Any] = Field(default_factory=dict)
    at: AwareDatetime


class SafeModeEvent(Model):
    """Bật hoặc thoát safe mode. `keys` là các sự kiện đã được xem xét tới lúc đó."""

    event_id: int | None = None
    kind: Literal["enter", "exit"]
    actor: str = Field(min_length=1)
    reason: str = Field(min_length=1)
    effective_from: date
    keys: tuple[str, ...] = ()
    at: AwareDatetime


def apply_calibration(
    points: tuple[float, float, float], calibration: Calibration
) -> tuple[float, float, float]:
    """Hiệu chỉnh vector (tăng, đi ngang, giảm). Nhiệt độ 1 và độ lệch 0 thì giữ nguyên đầu vào."""
    if (calibration.temperature, calibration.bias_up, calibration.bias_down) == (1.0, 0.0, 0.0):
        return points
    biases = (calibration.bias_up, 0.0, calibration.bias_down)
    scores = [
        math.log(max(point, MIN_PROBABILITY)) / calibration.temperature + bias
        for point, bias in zip(points, biases, strict=True)
    ]
    top = max(scores)  # trừ đi điểm lớn nhất để số mũ không tràn
    parts = [math.exp(score - top) for score in scores]
    total = sum(parts)
    return parts[0] / total, parts[1] / total, parts[2] / total


def state_statuses(events: Iterable[StateEvent]) -> dict[str, StateStatus]:
    """Trạng thái hiện hành của mỗi bản, từ nhật ký sự kiện theo thứ tự ghi."""
    found: dict[str, StateStatus] = {}
    for event in events:
        if event.kind == "created":
            found[event.state_id] = "pending"
        elif event.kind in _ACTIVATING:
            found[event.state_id] = "active"
        elif event.kind == "rejected":
            found[event.state_id] = "rejected"
        else:
            found[event.state_id] = "superseded"
    return found


def _activations(
    states: Sequence[LearnedState],
    events: Iterable[StateEvent],
    *,
    at: datetime,
    as_of: date,
    model_spec_version: str,
) -> list[LearnedState]:
    """Các bản lần lượt được đưa vào dùng đến lúc `at`, chỉ tính bản dùng được cho ngày `as_of`."""
    usable = {
        state.state_id: state
        for state in states
        if state.model_spec_version == model_spec_version and state.cutoff <= as_of
    }
    return [
        usable[event.state_id]
        for event in events
        if event.kind in _ACTIVATING and event.at <= at and event.state_id in usable
    ]


def active_state(
    states: Sequence[LearnedState],
    events: Iterable[StateEvent],
    *,
    at: datetime,
    as_of: date,
    model_spec_version: str,
) -> LearnedState | None:
    """Bản được duyệt hoặc khôi phục gần nhất tại lúc `at`, có mốc học không sau `as_of`."""
    found = _activations(states, events, at=at, as_of=as_of, model_spec_version=model_spec_version)
    return found[-1] if found else None


def previous_state(
    states: Sequence[LearnedState],
    events: Iterable[StateEvent],
    *,
    at: datetime,
    as_of: date,
    model_spec_version: str,
) -> LearnedState | None:
    """Bản được dùng ngay trước bản đang dùng (trạng thái dự phòng của safe mode)."""
    found = _activations(states, events, at=at, as_of=as_of, model_spec_version=model_spec_version)
    older = [state for state in found if state.state_id != found[-1].state_id]
    return older[-1] if older else None


def safe_mode_at(
    events: Iterable[SafeModeEvent], *, at: datetime, as_of: date
) -> SafeModeEvent | None:
    """Sự kiện bật safe mode đang có hiệu lực cho dự báo của ngày `as_of`, tạo lúc `at`."""
    known = [event for event in events if event.at <= at]
    if not known or known[-1].kind == "exit" or known[-1].effective_from > as_of:
        return None
    return known[-1]
