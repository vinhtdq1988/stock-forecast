"""Ngữ cảnh của lần chạy: `run_id`, bước và mã đang xử lý, dùng cho nhật ký."""

import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, replace


@dataclass(frozen=True)
class RunContext:
    """Ngữ cảnh của lần chạy hiện tại (`run_id`, bước, mã), tự gắn vào mọi dòng nhật ký."""

    run_id: str | None = None
    step: str | None = None
    symbol: str | None = None


_current: ContextVar[RunContext | None] = ContextVar("run_context", default=None)


def current() -> RunContext:
    return _current.get() or RunContext()


def start_run() -> str:
    """Bắt đầu một lần chạy mới và trả về `run_id` (UUID)."""
    run_id = str(uuid.uuid4())
    _current.set(RunContext(run_id=run_id))
    return run_id


@contextmanager
def scope(*, step: str | None = None, symbol: str | None = None) -> Iterator[RunContext]:
    """Gắn bước và mã trong khối lệnh. Giá trị không truyền thì giữ như bên ngoài."""
    outer = current()
    token = _current.set(
        replace(
            outer,
            step=outer.step if step is None else step,
            symbol=outer.symbol if symbol is None else symbol,
        )
    )
    try:
        yield current()
    finally:
        _current.reset(token)
