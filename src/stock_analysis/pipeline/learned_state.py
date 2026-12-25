"""Duyệt, từ chối và khôi phục trạng thái học (FR-035).

Mỗi việc chỉ ghi thêm sự kiện, không sửa trạng thái hay dự báo nào. Yêu cầu không hợp lệ là
`ConfigError` và không ghi gì.
"""

from collections.abc import Sequence
from datetime import datetime

from stock_analysis.core.errors import ConfigError
from stock_analysis.core.learned import LearnedState, StateEvent, StateEventKind, state_statuses
from stock_analysis.core.ports import LearnedStateRepository


def _require(repository: LearnedStateRepository, state_id: str) -> LearnedState:
    for state in repository.load_learned_states():
        if state.state_id == state_id:
            return state
    raise ConfigError(f"Không có trạng thái học “{state_id}”. Xem `sa state list`")


def _activate(
    repository: LearnedStateRepository,
    state: LearnedState,
    events: Sequence[StateEvent],
    kind: StateEventKind,
    *,
    actor: str,
    note: str,
    now: datetime,
) -> None:
    """Đưa `state` vào dùng và thay bản đang dùng của cùng cấu trúc, trong một transaction."""
    specs = {item.state_id: item.model_spec_version for item in repository.load_learned_states()}
    replaced = [
        StateEvent(
            state_id=name,
            kind="superseded",
            actor=actor,
            at=now,
            note=f"Thay bằng {state.state_id}",
        )
        for name, status in state_statuses(events).items()
        if status == "active"
        and name != state.state_id
        and specs.get(name) == state.model_spec_version
    ]
    chosen = StateEvent(state_id=state.state_id, kind=kind, actor=actor, at=now, note=note)
    repository.save_state_events([*replaced, chosen])


def _require_pending(events: Sequence[StateEvent], state_id: str) -> None:
    status = state_statuses(events).get(state_id)
    if status != "pending":
        raise ConfigError(f"Trạng thái “{state_id}” không còn chờ duyệt (đang là {status})")


def approve_state(
    repository: LearnedStateRepository, state_id: str, *, actor: str, note: str, now: datetime
) -> LearnedState:
    """Duyệt một bản đang chờ. Dự báo tạo sau đó dùng bản này."""
    state = _require(repository, state_id)
    events = repository.load_state_events()
    _require_pending(events, state_id)
    _activate(repository, state, events, "approved", actor=actor, note=note, now=now)
    return state


def reject_state(
    repository: LearnedStateRepository, state_id: str, *, actor: str, note: str, now: datetime
) -> LearnedState:
    """Từ chối một bản đang chờ; trạng thái đang dùng giữ nguyên."""
    state = _require(repository, state_id)
    _require_pending(repository.load_state_events(), state_id)
    repository.save_state_events(
        [StateEvent(state_id=state_id, kind="rejected", actor=actor, at=now, note=note)]
    )
    return state


def rollback_state(
    repository: LearnedStateRepository, state_id: str, *, actor: str, note: str, now: datetime
) -> LearnedState:
    """Khôi phục một bản đã từng được duyệt. Dự báo cũ không đổi."""
    state = _require(repository, state_id)
    events = repository.load_state_events()
    if not any(event.state_id == state_id and event.kind == "approved" for event in events):
        raise ConfigError(f"Trạng thái “{state_id}” chưa từng được duyệt nên không khôi phục được")
    if state_statuses(events).get(state_id) == "active":
        raise ConfigError(f"Trạng thái “{state_id}” đang được dùng rồi")
    _activate(repository, state, events, "restored", actor=actor, note=note, now=now)
    return state
